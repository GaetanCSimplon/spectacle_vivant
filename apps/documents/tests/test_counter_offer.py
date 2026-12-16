"""Counter-offer on an option, floor price reminder, next document (PAR-03, PAR-04, CTR-12)."""

from decimal import Decimal as D

import pytest
from django.urls import reverse

from apps.accounts.models import Membership
from apps.addressbook.models import Promoter
from apps.gigs.models import Gig
from apps.gigs.tests.test_paratge_card import _gig, _login
from apps.tenants.factories import TenantFactory
from apps.tenants.models import Tenant

from .. import invoicing
from ..models import Invoice, Quote

pytestmark = pytest.mark.django_db

# The date of `_gig()`: 2500 €, floor price around 1842 €.


def _offer(client, gig, price="3000.00"):
    return client.post(reverse("documents:counter-offer", args=[gig.pk]), {"price": price})


def _card(client, gig):
    return client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()


def test_the_button_is_only_on_an_option(client):
    gig = _gig(status=Gig.Status.OPTION)
    _login(client, gig.tenant)
    action = reverse("documents:counter-offer", args=[gig.pk])

    assert action in _card(client, gig)
    Gig.objects.filter(pk=gig.pk).update(status=Gig.Status.CONFIRMED)
    assert action not in _card(client, gig)


def test_the_typed_price_is_the_one_offered(client):
    gig = _gig(status=Gig.Status.OPTION)
    _login(client, gig.tenant)

    url = reverse("gigs:simulation", args=[gig.pk])
    content = client.get(url, {"price": "3100"}, HTTP_HX_REQUEST="true").content.decode()

    assert 'name="price" value="3100"' in content


def test_the_counter_offer_is_a_draft_quote_and_leaves_the_date(client):
    gig = _gig(status=Gig.Status.OPTION)
    _login(client, gig.tenant)

    response = _offer(client, gig)

    quote = Quote.objects.get(gig=gig)
    assert response.url == reverse("documents:document-detail", args=[gig.pk, "devis", quote.pk])
    assert quote.is_draft and quote.total_excl_tax == D("3000.00")
    gig.refresh_from_db()
    assert gig.price == D("2500.00")


@pytest.mark.parametrize("price", ["0", "-5", "abc", ""])
def test_a_wrong_price_creates_nothing(client, price):
    gig = _gig(status=Gig.Status.OPTION)
    _login(client, gig.tenant)

    assert _offer(client, gig, price).status_code == 302
    assert not Quote.objects.exists()


@pytest.mark.parametrize("case", ["member", "plan", "confirmed", "other_tenant"])
def test_the_counter_offer_is_refused(client, case):
    gig = _gig(status=Gig.Status.CONFIRMED if case == "confirmed" else Gig.Status.OPTION)
    if case == "plan":
        Tenant.objects.filter(pk=gig.tenant_id).update(plan=Tenant.Plan.PILOTAGE)
    role = Membership.Role.MEMBER if case == "member" else Membership.Role.OWNER
    _login(client, TenantFactory() if case == "other_tenant" else gig.tenant, role)

    assert _offer(client, gig).status_code == (403 if case in ("member", "plan") else 404)
    assert not Quote.objects.exists()


def _quote_page(client, gig, price):
    quote = invoicing.create_quote(gig, price=D(price))
    url = reverse("documents:document-detail", args=[gig.pk, "devis", quote.pk])
    return client.get(url).content.decode()


def test_a_quote_under_the_floor_price_is_reminded_not_blocked(client):
    gig = _gig()
    _login(client, gig.tenant)

    assert "sous le prix plancher" in _quote_page(client, gig, "1000")
    assert "sous le prix plancher" not in _quote_page(client, gig, "2500")
    quote = invoicing.create_quote(gig, price=D("1000"))
    fields = {"address": "1 rue des Arts, Lyon", "siret": "12345678900012"}
    Tenant.objects.filter(pk=gig.tenant_id).update(**fields)
    Promoter.objects.filter(pk=gig.promoter_id).update(billing_address="3 place, Nîmes")
    quote = Quote.objects.select_related("tenant", "gig__promoter").get(pk=quote.pk)
    invoicing.issue_quote(quote)  # nothing blocks
    assert not quote.is_draft


def test_the_floor_price_is_not_shown_to_a_manager(client):
    gig = _gig()
    _login(client, gig.tenant, Membership.Role.MEMBER)

    assert "sous le prix plancher" not in _quote_page(client, gig, "1000")


def test_the_primary_button_follows_the_next_step(client):
    gig = _gig()
    gig.refresh_from_db()

    def step():
        return invoicing.next_step(
            gig, Invoice.objects.filter(gig=gig), Quote.objects.filter(gig=gig)
        )

    assert step() == "quote"
    invoicing.create_quote(gig)
    assert step() == Invoice.Kind.DEPOSIT
    gig.deposit_percent = D("0")
    assert step() == Invoice.Kind.FULL
    invoicing.create_invoice(gig, Invoice.Kind.DEPOSIT)
    assert step() == Invoice.Kind.BALANCE
    invoicing.create_invoice(gig, Invoice.Kind.BALANCE)
    assert step() is None
    gig.status = Gig.Status.CANCELLED
    assert step() is None


def test_quote_is_first_and_primary_without_one(client):
    gig = _gig()
    _login(client, gig.tenant)

    content = client.get(reverse("documents:billing", args=[gig.pk])).content.decode()

    buttons = content[content.index("Nouveau document") :]
    assert buttons.index(">Devis</button>") < buttons.index("acompte</button>")
    assert 'btn-primary">Devis</button>' in buttons


def test_the_planned_price_of_the_billing_page_includes_the_extra_fees(client):
    gig = _gig(extra_fees_amount=D("200"))
    _login(client, gig.tenant)

    content = client.get(reverse("documents:billing", args=[gig.pk])).content.decode()

    planned = content[content.index("Prix prévu") : content.index("Déjà facturé")]
    assert "2700,00" in planned
