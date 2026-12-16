"""An accepted quote offers to copy its amounts to the date (CTR-11)."""

import datetime
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.factories import UserFactory
from apps.documents import invoicing
from apps.documents.models import LineKind
from apps.finance import bord, dashboard, services
from apps.finance.tests.helpers import TENANT_FIELDS, issued_invoice, make_gig
from apps.gigs import services as gig_services
from apps.gigs.models import Gig
from apps.tenants.factories import MembershipFactory, TenantFactory

pytestmark = pytest.mark.django_db

TODAY = timezone.localdate()
D = Decimal


@pytest.fixture(autouse=True)
def _media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def tenant():
    return TenantFactory(**TENANT_FIELDS)


def _gig(tenant, price="1500.00", **fields):
    return make_gig(
        tenant=tenant,
        price=price,
        gig_fields={"status": Gig.Status.CONFIRMED, "date": TODAY, **fields},
    )


def _quote(gig, *lines):
    quote = invoicing.create_quote(gig)
    for kind, amount in lines:
        invoicing.add_line(quote, kind.label, D(amount), kind=kind)
    invoicing.issue_quote(quote)
    return quote


def _login(client, tenant, role="member"):
    user = UserFactory()
    MembershipFactory(user=user, tenant=tenant, role=role)
    client.force_login(user)
    return client


def _url(gig, quote, name="quote-price"):
    return reverse(f"documents:{name}", args=[gig.pk, quote.pk])


def test_accepting_then_confirming_splits_cession_and_fees(client, tenant):
    gig = _gig(tenant)
    quote = _quote(gig, (LineKind.TRANSPORT, "200.00"))
    _login(client, tenant)

    response = client.post(_url(gig, quote, "quote-accept"), {"accepted_on": TODAY})
    assert response.url == _url(gig, quote)
    assert "1\xa0700" in client.get(response.url).content.decode()

    client.post(response.url)
    gig.refresh_from_db()
    assert (gig.price, gig.extra_fees_amount) == (D("1500.00"), D("200.00"))
    assert gig.extra_fees_accepted and gig.extra_fees_description
    assert quote.number in gig.price_changes.first().note
    assert services.gig_balance(gig).planned_excl_tax == D("1700.00")
    assert dashboard.year_overview(tenant, TODAY.year)["to_invoice"] == D("1700.00")
    total = invoicing.create_invoice(gig, "full")
    assert total.total_excl_tax == D("1700.00")


def test_not_confirming_changes_nothing(client, tenant):
    gig = _gig(tenant)
    quote = _quote(gig, (LineKind.TRANSPORT, "200.00"))
    _login(client, tenant).post(_url(gig, quote, "quote-accept"), {"accepted_on": TODAY})
    client.get(_url(gig, quote))
    gig.refresh_from_db()
    assert gig.extra_fees_amount is None and not gig.price_changes.filter(note__contains="Devis")


def test_a_discount_comes_off_the_price(tenant):
    gig = _gig(tenant)
    update = gig_services.quote_price_update(gig, _quote(gig, (LineKind.DISCOUNT, "-100.00")))
    assert (update["price"], update["fees"]) == (D("1400.00"), D("0"))


def test_a_quote_equal_to_the_date_or_without_a_cession_line(tenant):
    gig = _gig(tenant)
    assert gig_services.quote_price_update(gig, _quote(gig)) is None
    quote = invoicing.create_quote(
        gig, [{"label": "Repas", "unit_price_excl_tax": D("50"), "kind": LineKind.MEAL}]
    )
    update = gig_services.quote_price_update(gig, quote)
    assert (update["price"], update["fees"]) == (D("1500.00"), D("50.00"))


def test_a_locked_price_offers_nothing(client, tenant):
    gig = _gig(tenant)
    quote = _quote(gig, (LineKind.TRANSPORT, "200.00"))
    issued_invoice(gig)
    _login(client, tenant)
    response = client.post(_url(gig, quote, "quote-accept"), {"accepted_on": TODAY})
    assert response.url == reverse("documents:document-detail", args=[gig.pk, "devis", quote.pk])
    client.post(_url(gig, quote))
    gig.refresh_from_db()
    assert gig.extra_fees_amount is None


def test_the_quote_of_another_structure_or_not_accepted_is_404(client, tenant):
    gig = _gig(tenant)
    quote = _quote(gig, (LineKind.TRANSPORT, "200.00"))
    _login(client, tenant)
    assert client.post(_url(gig, quote)).status_code == 404  # not accepted
    invoicing.accept_quote(quote, TODAY)
    _login(client, TenantFactory(**TENANT_FIELDS))
    assert client.get(_url(gig, quote)).status_code == 404
    assert client.post(_url(gig, quote)).status_code == 404


# --- the two lines of figures (BRD-05, BRD-06) -------------------------------


def test_left_to_invoice_and_to_collect_with_their_dates(client, tenant):
    billed = _gig(tenant, price="4300.00")
    issued_invoice(billed)
    waiting = _gig(tenant, price="1050.00")
    _gig(tenant, price="900.00", status=Gig.Status.OPTION)
    _gig(tenant, price="700.00", status=Gig.Status.CANCELLED)
    other = _gig(TenantFactory(**TENANT_FIELDS))

    year = datetime.date(TODAY.year, 1, 1), datetime.date(TODAY.year, 12, 31)
    money = bord.money_lines(tenant, bord.Filters(*year), TODAY)
    assert money["planned"] == D("5350.00") and money["to_invoice"] == D("1050.00")
    assert [row["gig"] for row in money["to_invoice_rows"]] == [waiting]
    assert [row["gig"] for row in money["to_collect_rows"]] == [billed]
    assert money["invoiced_incl_tax"] - money["received"] == money["to_collect"]

    _login(client, tenant, role="owner")
    for name in ("home", "tenants:profile"):
        page = client.get(reverse(name)).content.decode()
        assert reverse("documents:billing", args=[waiting.pk]) in page
        assert reverse("documents:billing", args=[other.pk]) not in page


def test_a_credit_note_puts_the_amount_back_to_invoice(tenant):
    gig = _gig(tenant)
    note = invoicing.create_credit_note(issued_invoice(gig))
    invoicing.issue_invoice(note)
    money = dashboard.year_overview(tenant, TODAY.year)
    assert money["to_invoice"] == D("1500.00") and money["to_collect"] == D("0")
