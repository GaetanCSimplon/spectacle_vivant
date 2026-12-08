"""A manager (role `member`) cannot delete, nor commit money or contracts: the owner can."""

import datetime

import pytest
from django.urls import reverse

from apps.accounts.models import Membership
from apps.addressbook.factories import ContactFactory, PromoterFactory, VenueFactory
from apps.catalog.factories import ShowFactory
from apps.documents import invoicing
from apps.documents.factories import make_contract_ready
from apps.documents.models import Contract, Invoice, Quote
from apps.documents.services import generate_contract_pdf
from apps.finance import services as finance_services
from apps.finance.models import Expense, Payment
from apps.finance.tests.helpers import TENANT_FIELDS, issued_invoice, make_gig
from apps.gigs.models import Gig
from apps.tenants.factories import MembershipFactory

pytestmark = pytest.mark.django_db

TODAY = datetime.date(2026, 10, 3)


@pytest.fixture(autouse=True)
def _media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def _login(client, role):
    membership = MembershipFactory(
        role=role, **{f"tenant__{k}": v for k, v in TENANT_FIELDS.items()}
    )
    client.force_login(membership.user)
    return membership.tenant


@pytest.fixture
def manager(client):
    return _login(client, Membership.Role.MEMBER)


@pytest.fixture
def owner(client):
    return _login(client, Membership.Role.OWNER)


DELETABLE = [
    ("gigs:delete", lambda tenant: make_gig(tenant=tenant)),
    ("catalog:show-delete", lambda tenant: ShowFactory(tenant=tenant)),
    ("addressbook:promoter-delete", lambda tenant: PromoterFactory(tenant=tenant)),
    ("addressbook:venue-delete", lambda tenant: VenueFactory(tenant=tenant)),
    ("addressbook:contact-delete", lambda tenant: ContactFactory(tenant=tenant)),
]


@pytest.mark.parametrize("name,make", DELETABLE)
def test_a_manager_cannot_delete(client, manager, name, make):
    obj = make(manager)
    url = reverse(name, args=[obj.pk])

    assert client.get(url).status_code == 403
    assert client.post(url).status_code == 403
    assert type(obj).objects.filter(pk=obj.pk).exists()


@pytest.mark.parametrize("name,make", DELETABLE)
def test_the_owner_can_still_delete(client, owner, name, make):
    obj = make(owner)

    assert client.post(reverse(name, args=[obj.pk])).status_code == 302
    assert not type(obj).objects.filter(pk=obj.pk).exists()


def _draft_invoice(tenant):
    gig = make_gig(tenant=tenant, price="1000.00")
    return gig, invoicing.create_invoice(gig, Invoice.Kind.FULL)


def test_a_manager_cannot_issue_an_invoice_or_a_credit_note(client, manager):
    gig, draft = _draft_invoice(manager)
    note = invoicing.create_credit_note(issued_invoice(make_gig(tenant=manager, price="500.00")))

    for document in (draft, note):
        url = reverse("documents:document-issue", args=[document.gig.pk, "factures", document.pk])
        assert client.get(url).status_code == 403
        assert client.post(url).status_code == 403
        document.refresh_from_db()
        assert document.is_draft and not document.number

    page = client.get(reverse("documents:document-detail", args=[gig.pk, "factures", draft.pk]))
    assert f"/factures/{draft.pk}/emettre/" not in page.content.decode()
    assert "réservée au propriétaire" in page.content.decode()


def test_the_owner_sees_the_issue_button(client, owner):
    gig, draft = _draft_invoice(owner)

    page = client.get(reverse("documents:document-detail", args=[gig.pk, "factures", draft.pk]))

    assert f"/factures/{draft.pk}/emettre/" in page.content.decode()


def test_a_manager_keeps_drafts_quotes_and_expenses(client, manager):
    gig = make_gig(tenant=manager, price="1000.00")
    client.post(reverse("documents:invoice-create", args=[gig.pk, "totale"]))
    assert Invoice.objects.get(gig=gig).is_draft

    quote = invoicing.create_quote(gig)
    client.post(reverse("documents:document-issue", args=[gig.pk, "devis", quote.pk]))
    assert Quote.objects.get(pk=quote.pk).number

    client.post(
        reverse("finance:expense-add", args=[gig.pk]),
        {"category": "transport", "label": "Essence", "amount": "40", "date": "2026-10-03"},
    )
    assert Expense.objects.filter(gig=gig).exists()


def _paid(tenant):
    invoice = issued_invoice(make_gig(tenant=tenant, price="1000.00"))
    payment = finance_services.record_payment(invoice, "400.00", TODAY, "transfer")
    return invoice.gig, payment


def test_a_manager_cannot_change_a_payment(client, manager):
    gig, payment = _paid(manager)
    edit = reverse("finance:payment-edit", args=[gig.pk, payment.pk])
    delete = reverse("finance:payment-delete", args=[gig.pk, payment.pk])
    data = {"amount": "100.00", "date": "2026-10-03", "method": "transfer"}

    assert client.get(edit).status_code == 403
    assert client.post(edit, data).status_code == 403
    assert client.post(delete).status_code == 403
    assert Payment.objects.get(pk=payment.pk).amount == 400

    page = client.get(reverse("finance:page", args=[gig.pk])).content.decode()
    assert edit not in page and delete not in page


def test_the_owner_sees_the_payment_buttons(client, owner):
    gig, payment = _paid(owner)

    page = client.get(reverse("finance:page", args=[gig.pk])).content.decode()

    assert reverse("finance:payment-edit", args=[gig.pk, payment.pk]) in page
    assert reverse("finance:payment-delete", args=[gig.pk, payment.pk]) in page


def _contract_to_sign(tenant):
    gig = make_gig(tenant=tenant, price="1000.00")
    Gig.objects.filter(pk=gig.pk).update(status=Gig.Status.CONFIRMED)
    gig.refresh_from_db()
    make_contract_ready(gig)
    generate_contract_pdf(gig)
    return gig


@pytest.mark.slow
def test_a_manager_cannot_mark_a_contract_signed(client, manager):
    gig = _contract_to_sign(manager)
    url = reverse("documents:contract-sign", args=[gig.pk])

    assert client.get(url).status_code == 403
    assert client.post(url).status_code == 403
    assert Contract.objects.get(gig=gig).status != Contract.Status.SIGNED
    assert Gig.objects.get(pk=gig.pk).status == Gig.Status.CONFIRMED

    page = client.get(reverse("documents:contract-history", args=[gig.pk])).content.decode()
    assert url not in page
    assert "par le propriétaire" in page


@pytest.mark.slow
def test_the_owner_sees_the_sign_button(client, owner):
    gig = _contract_to_sign(owner)

    page = client.get(reverse("documents:contract-history", args=[gig.pk])).content.decode()

    assert reverse("documents:contract-sign", args=[gig.pk]) in page


PAGES = [
    ("gigs:detail", "gigs:delete", lambda tenant: make_gig(tenant=tenant)),
    ("catalog:show-detail", "catalog:show-delete", lambda tenant: ShowFactory(tenant=tenant)),
    (
        "addressbook:promoter-detail",
        "addressbook:promoter-delete",
        lambda tenant: PromoterFactory(tenant=tenant),
    ),
    (
        "addressbook:venue-detail",
        "addressbook:venue-delete",
        lambda tenant: VenueFactory(tenant=tenant),
    ),
    (
        "addressbook:contact-update",
        "addressbook:contact-delete",
        lambda tenant: ContactFactory(tenant=tenant),
    ),
]


@pytest.mark.parametrize("page,delete,make", PAGES)
@pytest.mark.parametrize("role", Membership.Role.values)
def test_only_the_owner_sees_the_delete_link(client, role, page, delete, make):
    obj = make(_login(client, role))

    response = client.get(reverse(page, args=[obj.pk]))

    assert response.status_code == 200
    shown = reverse(delete, args=[obj.pk]) in response.content.decode()
    assert shown == (role == Membership.Role.OWNER)
