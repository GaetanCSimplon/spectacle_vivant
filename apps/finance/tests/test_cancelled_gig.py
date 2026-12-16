"""A cancelled gig must not look like money still expected (issued invoices stay, by law)."""

import datetime
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.documents import invoicing
from apps.finance import bord, dashboard, services
from apps.finance.factories import ExpenseFactory
from apps.gigs.models import Gig
from apps.tenants.factories import MembershipFactory, TenantFactory

from .helpers import TENANT_FIELDS, issued_invoice, make_gig

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def _setup(client, cancelled=True):
    membership = MembershipFactory(
        tenant__name=TENANT_FIELDS["name"],
        tenant__address=TENANT_FIELDS["address"],
        tenant__siret=TENANT_FIELDS["siret"],
        tenant__vat_regime=TENANT_FIELDS["vat_regime"],
        tenant__iban=TENANT_FIELDS["iban"],
    )
    client.force_login(membership.user)
    gig = make_gig(tenant=membership.tenant)
    invoice = issued_invoice(gig)
    if cancelled:
        gig.status = Gig.Status.CANCELLED
        gig.save()
    return gig, invoice


def test_cancel_page_warns_about_issued_invoices(client):
    gig, invoice = _setup(client, cancelled=False)
    content = client.get(reverse("gigs:cancel", args=[gig.pk])).content.decode()
    assert invoice.number in content
    assert "avoir" in content


def test_cancel_page_has_no_warning_without_invoice(client):
    gig, _ = _setup(client, cancelled=False)
    other = make_gig(tenant=gig.tenant)
    content = client.get(reverse("gigs:cancel", args=[other.pk])).content.decode()
    assert "factures émises restent" not in content


def test_cancelled_gig_shows_its_price_as_struck_out(client):
    gig, _ = _setup(client)
    content = client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()
    assert "date annulée" in content


def test_cancelled_gig_warns_on_billing_and_finance_pages(client):
    gig, _ = _setup(client)
    assert (
        "Cette date est annulée"
        in client.get(reverse("documents:billing", args=[gig.pk])).content.decode()
    )
    assert (
        "Cette date est annulée"
        in client.get(reverse("finance:page", args=[gig.pk])).content.decode()
    )


def test_home_flags_unpaid_invoices_of_a_cancelled_gig(client):
    _setup(client)
    content = client.get(reverse("home")).content.decode()
    assert "Date annulée" in content


def test_home_does_not_flag_a_live_gig(client):
    _setup(client, cancelled=False)
    assert "Date annulée" not in client.get(reverse("home")).content.decode()


# --- amounts (retours recette n°2, PR 2) ------------------------------------

D = Decimal
TODAY = timezone.localdate()


def _gig(tenant, status=Gig.Status.CONFIRMED, price="1000.00"):
    return make_gig(tenant=tenant, price=price, gig_fields={"status": status, "date": TODAY})


def _cancel(gig):
    Gig.objects.filter(pk=gig.pk).update(status=Gig.Status.CANCELLED)
    gig.refresh_from_db()
    return gig


def _filters(**kwargs):
    return bord.Filters(start=TODAY, end=TODAY, **kwargs)


def test_a_cancelled_date_without_money_leaves_the_operations():
    tenant = TenantFactory(**TENANT_FIELDS)
    _gig(tenant, Gig.Status.CANCELLED)

    assert bord.operations(tenant, _filters()) == []


@pytest.mark.parametrize("figure", ["planned", "signed", "invoiced"])
def test_the_total_of_the_operations_matches_the_cards(figure):
    tenant = TenantFactory(**TENANT_FIELDS)
    _gig(tenant, price="1000.00")
    _gig(tenant, Gig.Status.SIGNED, price="500.00")
    _gig(tenant, Gig.Status.OPTION, price="300.00")
    cancelled = _gig(tenant, price="900.00")
    issued_invoice(cancelled)  # no credit note: still invoiced, so still listed
    ExpenseFactory(gig=_cancel(cancelled), amount="60.00", date=TODAY)

    filters = _filters(figure=figure)
    total = bord.operations_total(bord.operations(tenant, filters))

    assert total["credit"] == bord.revenue(tenant, filters)[figure]
    assert total["debit"] == bord.expenses(tenant, filters)["total"] == D("60.00")


def test_only_the_real_money_of_a_cancelled_date_stays():
    tenant = TenantFactory(**TENANT_FIELDS)
    gig = _gig(tenant)
    invoice = issued_invoice(gig)
    services.record_payment(invoice, "300.00", TODAY, "transfer")
    ExpenseFactory(gig=gig, amount="60.00", date=TODAY)
    _cancel(gig)

    [row] = bord.operations(tenant, _filters())
    totals = bord.revenue(tenant, _filters())
    balance = services.gig_balance(gig)
    overview = dashboard.year_overview(tenant, TODAY.year)

    assert (row["status"], row["amount"], row["debit"]) == ("cancelled", D("0"), D("60.00"))
    assert (totals["planned"], totals["signed"], totals["expected"]) == (0, 0, 0)
    assert totals["received"] == D("300.00")
    assert bord.receivables(tenant, TODAY)["remaining"] == 0
    assert (balance.planned_excl_tax, balance.planned_incl_tax, balance.outstanding) == (0, 0, 0)
    assert (balance.received, balance.spent) == (D("300.00"), D("60.00"))
    assert (overview["planned"], overview["invoiced_incl_tax"], overview["to_collect"]) == (0, 0, 0)
    assert (overview["received"], overview["spent"]) == (D("300.00"), D("60.00"))


def test_an_open_invoice_of_a_cancelled_date_is_reminded_but_not_expected():
    tenant = TenantFactory(**TENANT_FIELDS)
    gig = _gig(tenant)
    invoice = issued_invoice(gig)
    type(invoice).objects.filter(pk=invoice.pk).update(due_date=TODAY - datetime.timedelta(days=3))
    _cancel(gig)

    assert dashboard.awaiting_payment(tenant, TODAY) == []
    assert bord.attention(tenant, TODAY) == ([], 0)
    [alert] = dashboard.alerts(tenant, TODAY)["items"]
    assert invoice.number in alert["text"] and "avoir" in alert["text"]
    assert dashboard.alerts(TenantFactory(**TENANT_FIELDS), TODAY)["items"] == []


def test_a_credited_invoice_of_a_cancelled_date_is_no_longer_reminded():
    """A deposit paid in part, then credited: the credit note is done, no reminder left."""
    tenant = TenantFactory(**TENANT_FIELDS)
    gig = _gig(tenant)
    invoice = issued_invoice(gig)
    services.record_payment(invoice, "100.00", TODAY, "transfer")
    _cancel(gig)
    assert len(dashboard.alerts(tenant, TODAY)["items"]) == 1

    note = invoicing.create_credit_note(invoice)  # the unpaid part only: the invoice stays issued
    invoicing.remove_line(note.lines.get())
    invoicing.add_line(note, "Annulation", "-500.00")
    invoicing.issue_invoice(note)

    assert dashboard.alerts(tenant, TODAY)["items"] == []
