"""Paratge on a date: the costs of the date and its card (owner only)."""

from decimal import Decimal as D

import pytest
from django.urls import reverse

from apps.accounts.factories import UserFactory
from apps.accounts.models import Membership
from apps.addressbook.factories import PromoterFactory, VenueFactory
from apps.catalog.factories import ShowFactory
from apps.finance.services import gig_paratge
from apps.gigs.factories import GigFactory, GigMemberFactory
from apps.gigs.models import Gig
from apps.gigs.services import create_gig_from_wizard_data
from apps.tenants import data_export
from apps.tenants.factories import PersonFactory, TenantFactory

pytestmark = pytest.mark.django_db

MODEL = {"artists_count": 4, "artist_fee": D("250"), "technical_cost": D("300")}


def _gig(**kwargs):
    tenant = TenantFactory()
    show = ShowFactory(tenant=tenant, **MODEL)
    return GigFactory(tenant=tenant, show=show, price=D("2500"), **kwargs)


def _login(client, tenant, role=Membership.Role.OWNER):
    user = UserFactory()
    Membership.objects.create(user=user, tenant=tenant, role=role)
    client.force_login(user)


def _member(gig, amount):
    return GigMemberFactory(gig=gig, person=PersonFactory(tenant=gig.tenant), cachet_amount=amount)


def _post(client, gig, **values):
    data = {name: values.get(name, "") for name in Gig.COST_FIELDS}
    return client.post(reverse("gigs:costs", args=[gig.pk]), data, HTTP_HX_REQUEST="true")


def test_the_costs_of_the_show_are_copied_on_a_new_date():
    tenant = TenantFactory()
    show = ShowFactory(tenant=tenant, travel_cost=D("450"), **MODEL)
    data = {
        "show_id": show.pk,
        "promoter_id": PromoterFactory(tenant=tenant).pk,
        "venue_id": VenueFactory(tenant=tenant).pk,
        "date": "2027-05-01",
        "price": "2500",
    }

    gig = create_gig_from_wizard_data(tenant, data)

    assert (gig.technical_cost, gig.travel_cost, gig.admin_cost) == (D("300"), D("450"), None)


def test_an_empty_cost_falls_back_on_the_show_and_zero_does_not():
    # 2500 x 0.95 - 4 x 250 x 1.45 = 925, minus the technical cost.
    assert gig_paratge(_gig()).result.balance == D("625.00")
    assert gig_paratge(_gig(technical_cost=D("0"))).result.balance == D("925.00")


def test_the_team_replaces_the_model_when_every_cachet_is_filled():
    gig = _gig()
    for amount in (D("500"), D("500"), D("0")):
        _member(gig, amount)
    GigMemberFactory(gig=gig, person=None)  # typed by hand: no cachet field, ignored

    estimate = gig_paratge(gig)

    assert estimate.from_team and not estimate.team_incomplete
    assert estimate.result.balance == D("625.00")  # 2375 - 1450 - 300
    assert estimate.result.max_fee == D("715.52")  # two paid people, not three


def test_a_partial_team_is_not_counted():
    gig = _gig()
    _member(gig, D("100"))
    _member(gig, None)

    estimate = gig_paratge(gig)

    assert estimate.team_incomplete and not estimate.from_team
    assert estimate.result.balance == D("625.00")


def test_a_full_team_needs_no_fee_on_the_show():
    gig = _gig()
    gig.show.artist_fee = None
    assert gig_paratge(gig).result is None

    _member(gig, D("100"))

    assert gig_paratge(gig).result is not None


def test_the_owner_sees_the_card_and_no_figure_on_missing_data(client):
    gig = _gig()
    _login(client, gig.tenant)
    url = reverse("gigs:detail", args=[gig.pk])

    assert "Solde prévisionnel</p>" in client.get(url).content.decode()

    gig.show.artist_fee = None
    gig.show.save()
    page = client.get(url).content.decode()

    assert "cachet brut par artiste" in page
    assert "Solde prévisionnel" not in page


def test_a_cancelled_date_has_no_card_and_takes_no_cost(client):
    gig = _gig(status=Gig.Status.CANCELLED)
    _login(client, gig.tenant)

    assert 'id="paratge"' not in client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()
    assert _post(client, gig, travel_cost="10").status_code == 404


def test_the_owner_changes_the_costs_without_touching_the_show(client):
    gig = _gig()
    _login(client, gig.tenant)

    response = _post(client, gig, technical_cost="100.50")

    gig.refresh_from_db()
    gig.show.refresh_from_db()
    assert (gig.technical_cost, gig.show.technical_cost) == (D("100.50"), D("300"))
    assert "824.50" in response.content.decode().replace(",", ".")


def test_a_negative_cost_is_refused(client):
    gig = _gig(technical_cost=D("50"))
    _login(client, gig.tenant)

    response = _post(client, gig, technical_cost="-1", travel_cost="20")

    gig.refresh_from_db()
    assert response.context["costs_form"].errors
    assert (gig.technical_cost, gig.travel_cost) == (D("50"), None)


def test_a_plain_member_sees_no_card_and_cannot_save(client):
    gig = _gig()
    _login(client, gig.tenant, Membership.Role.MEMBER)

    assert 'id="paratge"' not in client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()
    assert _post(client, gig, travel_cost="10").status_code == 403


def test_another_structure_gets_a_404(client):
    gig = _gig()
    _login(client, TenantFactory())

    assert _post(client, gig, travel_cost="10").status_code == 404
    gig.refresh_from_db()
    assert gig.travel_cost is None


def test_the_costs_are_exported_for_the_owner_only():
    gig = _gig(travel_cost=D("45.50"))

    header, rows = data_export.gigs_rows(gig.tenant, include_private=True)
    assert rows[0][header.index("Frais de route")] == "45,50"
    assert "Frais de route" not in data_export.gigs_rows(gig.tenant)[0]

    member = _member(gig, D("200"))
    member.actual_employer_cost = D("301.20")
    member.save()
    header, rows = data_export.gigs_rows(gig.tenant, include_private=True)
    assert rows[0][header.index("Coûts réels employeur")] == f"{member.name} : 301,20"


def test_an_actual_cost_replaces_the_estimation_in_paratge():
    gig = _gig()
    member = _member(gig, D("200"))
    estimated = gig_paratge(gig).result.balance

    member.actual_employer_cost = D("390")  # 100 more than 200 x 1.45
    member.save()

    assert gig_paratge(gig).result.balance == estimated - D("100")
    assert gig_paratge(gig, without=[member.pk]).result.balance == estimated + D("290")


def test_the_card_explains_why_its_balance_differs(client):
    gig = _gig()
    _login(client, gig.tenant)

    text = client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()

    assert "Ce solde diffère des « restes » de la date" in text
    assert "provision pour imprévus de 5 %" in text


def test_a_date_without_paratge_figures_says_what_is_missing_and_links_the_show(client):
    tenant = TenantFactory()
    gig = GigFactory(
        tenant=tenant,
        show=ShowFactory(tenant=tenant, artists_count=None, artist_fee=None),
        price=D("2500"),
    )
    _login(client, tenant)

    html = client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()

    assert "il manque sur le spectacle" in html
    assert "Compléter le spectacle" in html
    assert "Et si…" not in html


def test_the_calculated_paratge_volet_shows_estimated_figures(client):
    gig = _gig()
    _login(client, gig.tenant)

    html = client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()

    assert "Prix plancher" in html and "estimation" in html
    assert "Compléter le spectacle" not in html


def test_a_manager_does_not_see_the_paratge_volet(client):
    gig = _gig()
    _login(client, gig.tenant, Membership.Role.MEMBER)

    assert 'id="paratge"' not in client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()
