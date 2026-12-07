""" "Et si…" on a date: the levers, and nothing saved."""

from decimal import Decimal as D

import pytest
from django.urls import reverse

from apps.accounts.models import Membership
from apps.catalog.factories import ShowFundingFactory
from apps.catalog.models import ShowFunding
from apps.finance.services import gig_paratge
from apps.tenants.factories import TenantFactory

from .test_paratge_card import _gig, _login, _member

pytestmark = pytest.mark.django_db

# The date of `_gig()`: 2500 x 0.95 - 4 x 250 x 1.45 - 300 of technical cost = 625.


def _get(client, gig, **query):
    url = reverse("gigs:simulation", args=[gig.pk])
    return client.get(url, query, HTTP_HX_REQUEST="true")


def _pending(gig, amount, allocation):
    return ShowFundingFactory(
        tenant=gig.tenant,
        show=gig.show,
        amount=D(amount),
        status=ShowFunding.Status.REQUESTED,
        allocation=allocation,
    )


def test_another_price_and_covered_costs():
    gig = _gig(travel_cost=D("450"), other_cost=D("100"))

    assert gig_paratge(gig).result.balance == D("75.00")
    assert gig_paratge(gig, price=D("3000")).result.balance == D("550.00")
    assert gig_paratge(gig, free_costs=["travel_cost"]).result.balance == D("525.00")
    both = gig_paratge(gig, price=D("0"), free_costs=["travel_cost", "other_cost"])
    assert both.result.balance == D("-1750.00")  # a price of 0 is a price


def test_leaving_members_out_keeps_the_team_mode():
    gig = _gig()
    first, second = _member(gig, D("500")), _member(gig, D("400"))

    assert gig_paratge(gig, without=[first.pk]).result.balance == D("1495.00")
    alone = gig_paratge(gig, without=[first.pk, second.pk])
    assert alone.from_team and alone.result.balance == D("2075.00")  # not the model of the show
    assert alone.result.max_fee is None


def test_pending_funding_counts_only_when_obtained():
    gig = _gig()
    gig.show.creation_cost, gig.show.planned_dates = D("1000"), 10
    gig.show.surplus_choice = gig.show.SurplusChoice.CARRY
    gig.show.save()
    _pending(gig, "1500", ShowFunding.Allocation.CREATION)
    _pending(gig, "200", ShowFunding.Allocation.TOURING)

    assert gig_paratge(gig).result.balance == D("525.00")  # 625 - 1000 / 10
    # Creation paid off, 500 of surplus and 200 of touring aid spread over 10 dates.
    assert gig_paratge(gig, pending_obtained=True).result.balance == D("695.00")


def test_the_view_computes_the_levers_and_saves_nothing(client):
    gig = _gig(travel_cost=D("450"))
    first = _member(gig, D("500"))
    _member(gig, D("400"))
    _pending(gig, "200", ShowFunding.Allocation.TOURING)
    gig.show.planned_dates = 10
    gig.show.save()
    _login(client, gig.tenant)

    response = _get(
        client, gig, price="3000", without=first.pk, free_travel_cost="on", pending="on"
    )

    assert response.context["simulation"].result.balance == D("1990.00")
    assert "rien n'est enregistré" in response.content.decode()
    gig.refresh_from_db()
    assert (gig.price, gig.travel_cost, gig.members.count()) == (D("2500"), D("450"), 2)
    assert ShowFunding.objects.get().status == ShowFunding.Status.REQUESTED


def test_without_javascript_the_whole_page_is_returned(client):
    gig = _gig()
    _login(client, gig.tenant)

    response = client.get(reverse("gigs:simulation", args=[gig.pk]), {"price": "3000"})

    assert response.context["simulation"].result.balance == D("1100.00")
    assert 'id="paratge-simulation"' in response.content.decode()


@pytest.mark.parametrize("query", [{"price": "-1"}, {"price": "abc"}, {"without": "999999"}])
def test_a_refused_value_gives_no_figure(client, query):
    gig = _gig()
    _member(gig, D("500"))
    _login(client, gig.tenant)

    response = _get(client, gig, **query)

    assert "Simulation impossible" in response.content.decode()
    assert "simulation" not in response.context


def test_a_member_of_another_date_is_refused(client):
    gig, other = _gig(), _gig()
    _member(gig, D("500"))
    stranger = _member(other, D("500"))
    _login(client, gig.tenant)

    assert "simulation" not in _get(client, gig, without=stranger.pk).context


def test_owner_only_own_structure_and_live_dates(client):
    gig = _gig()
    url = reverse("gigs:simulation", args=[gig.pk])
    _login(client, TenantFactory())
    assert _get(client, gig).status_code == 404

    _login(client, gig.tenant, Membership.Role.MEMBER)
    assert _get(client, gig).status_code == 403

    _login(client, gig.tenant)
    assert client.post(url).status_code == 405
    gig.status = gig.Status.CANCELLED
    gig.save()
    assert _get(client, gig).status_code == 404


def test_no_figure_on_missing_data(client):
    gig = _gig()
    _pending(gig, "200", ShowFunding.Allocation.TOURING)
    _login(client, gig.tenant)

    # Obtaining a touring aid needs the planned dates, which the show does not have.
    page = _get(client, gig, pending="on").content.decode()
    assert "il manque sur le spectacle" in page and "Solde prévisionnel" not in page

    gig.show.artist_fee = None
    gig.show.save()
    detail = client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()
    assert 'id="paratge-simulation"' not in detail
