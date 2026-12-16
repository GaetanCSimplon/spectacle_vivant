"""The Paratge traffic light: header of a date, lists of dates, home (owner only)."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.factories import UserFactory
from apps.accounts.models import Membership
from apps.catalog.factories import ShowFactory
from apps.gigs.factories import GigFactory
from apps.tenants.factories import TenantFactory
from apps.tenants.models import Tenant

pytestmark = pytest.mark.django_db
Plan = Tenant.Plan
LOSS = "Paratge : Perte"


def _login(client, plan=Plan.COLLECTIF, role=Membership.Role.OWNER):
    tenant = TenantFactory(plan=plan)
    user = UserFactory()
    Membership.objects.create(user=user, tenant=tenant, role=role)
    client.force_login(user)
    return tenant


def _gig(tenant, **fields):
    show = ShowFactory(tenant=tenant, artists_count=4, artist_fee=300)
    fields = {"date": timezone.localdate() + timedelta(days=1), "price": 100, **fields}
    return GigFactory(tenant=tenant, show=show, **fields)


def _page(client, name, *args):
    return client.get(reverse(name, args=args)).content.decode()


def _header(client, gig):
    return _page(client, "gigs:detail", gig.pk).split('id="paratge-light"')[1].split("</div>")[0]


@pytest.mark.parametrize("plan", [Plan.DECOUVERTE, Plan.PILOTAGE, Plan.COLLECTIF])
def test_the_light_is_shown_in_every_plan_the_figures_in_collectif(client, plan):
    gig = _gig(_login(client, plan))

    header = _header(client, gig)

    assert LOSS in header
    assert ("Solde estimé" in header) == ("Et si" in header) == (plan == Plan.COLLECTIF)
    assert LOSS in _page(client, "gigs:list")
    assert LOSS in _page(client, "gigs:calendar") or gig.date.month != timezone.localdate().month
    assert LOSS in _page(client, "home")


def test_a_manager_sees_no_light(client):
    gig = _gig(_login(client, role=Membership.Role.MEMBER))

    for page in (
        _page(client, "gigs:detail", gig.pk),
        _page(client, "gigs:list"),
        _page(client, "home"),
    ):
        assert "Paratge :" not in page


@pytest.mark.parametrize("fields", [{"price": 0}, {"status": "cancelled"}])
def test_no_light_without_a_price_to_judge(client, fields):
    gig = _gig(_login(client), **fields)

    assert "Paratge :" not in _page(client, "gigs:detail", gig.pk)
    assert "Paratge :" not in _page(client, "gigs:list")


def test_an_unfilled_show_says_so_in_the_header_only(client):
    tenant = _login(client)
    gig = GigFactory(tenant=tenant, price=100, date=timezone.localdate() + timedelta(days=1))

    assert "non calculé" in _header(client, gig)
    assert "Paratge :" not in _page(client, "gigs:list")


def test_saving_the_costs_refreshes_the_light_of_the_header(client):
    gig = _gig(_login(client))

    response = client.post(
        reverse("gigs:costs", args=[gig.pk]), {"technical_cost": "10"}, HTTP_HX_REQUEST="true"
    )

    assert 'id="paratge-light" hx-swap-oob="true"' in response.content.decode()


@pytest.mark.parametrize("name", ["gigs:list", "home"])
def test_more_dates_cost_no_more_queries_for_the_light(client, django_assert_max_num_queries, name):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    tenant = _login(client, Plan.PILOTAGE)
    _gig(tenant)
    with CaptureQueriesContext(connection) as one:
        client.get(reverse(name))
    for _ in range(3):
        _gig(tenant)
    with django_assert_max_num_queries(len(one)):
        client.get(reverse(name))
