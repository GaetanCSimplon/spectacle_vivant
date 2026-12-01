"""Refunds to the organiser: negative amounts on a credit note (recette 2, PR D)."""

import datetime
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts.factories import UserFactory
from apps.documents import invoicing
from apps.documents.models import Invoice
from apps.gigs.models import Gig
from apps.tenants.services import create_tenant_for_user

from .. import bord, dashboard, exports, services
from ..models import Payment
from ..services import PaymentError
from .helpers import TENANT_FIELDS, issued_invoice, make_gig

pytestmark = pytest.mark.django_db

D = Decimal
TODAY = datetime.date.today()
TRANSFER = Payment.Method.TRANSFER


@pytest.fixture(autouse=True)
def _media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def _credited_invoice(paid="400.10", **gig_kwargs):
    """A 1000 € invoice with `paid` received on it, then fully credited."""
    invoice = issued_invoice(make_gig(price="1000.00", **gig_kwargs))
    payment = services.record_payment(invoice, paid, TODAY, TRANSFER)
    note = invoicing.create_credit_note(invoice)
    invoicing.issue_invoice(note)
    invoice.refresh_from_db()
    return invoice, note, payment


def _refund(note, amount):
    return services.record_refund(note, amount, TODAY, TRANSFER)


def test_a_refund_lowers_every_received_total_to_the_cent():
    invoice, note, _payment = _credited_invoice()
    gig, tenant = invoice.gig, invoice.tenant

    refund = _refund(note, "150.05")

    assert refund.amount == D("-150.05")
    assert services.gig_balance(gig).received == D("250.05")
    assert services.refundable_amount(note) == D("250.05")
    assert dashboard.year_totals(tenant, None)[1] == D("250.05")
    gigs = Gig.objects.filter(pk=gig.pk)
    assert bord.figures_for_gigs(tenant, gigs)["received"] == D("250.05")
    header, rows = exports.payments_rows(tenant, TODAY, TODAY)
    assert "-150,05" in [row[header.index("Montant")] for row in rows]


def test_a_refund_and_its_removal_leave_the_statuses_alone():
    invoice, note, _payment = _credited_invoice()

    refund = _refund(note, "400.10")
    services.delete_payment(refund)

    invoice.refresh_from_db()
    note.refresh_from_db()
    assert invoice.status == Invoice.Status.CANCELLED
    assert note.status == Invoice.Status.ISSUED
    assert services.refundable_amount(note) == D("400.10")


@pytest.mark.parametrize("amount", ["0", "-1", "400.11"])
def test_a_refund_stays_between_zero_and_the_money_received(amount):
    _invoice, note, _payment = _credited_invoice()

    with pytest.raises(PaymentError):
        _refund(note, amount)


def test_a_refund_never_exceeds_the_credit_note():
    invoice = issued_invoice(make_gig(price="1000.00"))
    services.record_payment(invoice, "1000.00", TODAY, TRANSFER)
    note = invoicing.create_credit_note(invoice)
    note.lines.update(unit_price_excl_tax=D("-100.00"))  # partial credit
    invoicing.refresh_totals(note)
    note.save()
    invoicing.issue_invoice(note)

    with pytest.raises(PaymentError):
        _refund(note, "100.01")
    _refund(note, "100.00")
    assert services.refundable_amount(note) == 0


def test_no_refund_on_an_invoice_nor_on_a_draft_credit_note():
    invoice = issued_invoice(make_gig(price="1000.00"))
    services.record_payment(invoice, "400.00", TODAY, TRANSFER)
    draft = invoicing.create_credit_note(invoice)

    for document in (invoice, draft):
        with pytest.raises(PaymentError):
            _refund(document, "10.00")


def test_a_refunded_payment_cannot_be_removed_or_lowered():
    _invoice, note, payment = _credited_invoice()
    _refund(note, "300.00")

    with pytest.raises(PaymentError):
        services.delete_payment(payment)
    payment.invoice.status = Invoice.Status.ISSUED  # a partial credit leaves it payable
    payment.invoice.save(update_fields=["status"])
    with pytest.raises(PaymentError):
        services.update_payment(payment, "299.99", TODAY, TRANSFER)
    payment.refresh_from_db()
    assert payment.amount == D("400.10")


def test_the_pages_offer_the_credit_note_and_record_the_refund(client):
    user = UserFactory()
    tenant = create_tenant_for_user(user)
    for field, value in TENANT_FIELDS.items():
        setattr(tenant, field, value)
    tenant.save()
    client.force_login(user)
    invoice = issued_invoice(make_gig(tenant=tenant, price="1000.00"))
    gig = invoice.gig
    cancel_url = reverse("gigs:cancel", args=[gig.pk])
    page = reverse("finance:page", args=[gig.pk])
    document = reverse("documents:document-detail", args=[gig.pk, "factures", invoice.pk])
    assert "De l'argent a été encaissé" not in client.get(cancel_url).content.decode()

    services.record_payment(invoice, "400.00", TODAY, TRANSFER)
    assert "encaissé sur" in client.get(cancel_url).content.decode()
    client.post(cancel_url)
    assert f'href="{document}"' in client.get(page).content.decode()

    note = invoicing.create_credit_note(invoice)
    invoicing.issue_invoice(note)
    url = reverse("finance:refund-add", args=[gig.pk, note.pk])
    assert url in client.get(page).content.decode()
    data = {"amount": "400.00", "date": TODAY.isoformat(), "method": TRANSFER}
    assert client.post(url, data).status_code == 302

    html = client.get(page).content.decode()
    assert "400,00 € remboursés" in html
    assert url not in html  # nothing left to give back
    rows = bord.cash_movements(tenant, bord.Filters(start=TODAY, end=TODAY, view="cash"), TODAY)
    assert [row["amount"] for row in rows if row["kind"] == "refunded"] == [D("-400.00")]


def test_another_tenant_cannot_refund_nor_delete_a_refund(client):
    invoice, note, _payment = _credited_invoice()
    refund = _refund(note, "10.00")
    intruder = UserFactory()
    create_tenant_for_user(intruder)
    client.force_login(intruder)
    data = {"amount": "1.00", "date": TODAY.isoformat(), "method": TRANSFER}

    add = reverse("finance:refund-add", args=[invoice.gig.pk, note.pk])
    delete = reverse("finance:payment-delete", args=[invoice.gig.pk, refund.pk])

    assert client.post(add, data).status_code == 404
    assert client.post(delete).status_code == 404
    assert Payment.objects.filter(invoice=note).count() == 1
