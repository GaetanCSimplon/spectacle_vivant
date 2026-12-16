from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import Membership
from apps.finance import services
from apps.finance.factories import ExpenseFactory
from apps.finance.tests.helpers import TENANT_FIELDS, issued_invoice, make_gig
from apps.gigs.factories import GigMemberFactory
from apps.tenants.factories import MembershipFactory

from ..factories import ShowFactory

pytestmark = pytest.mark.django_db

D = Decimal
URL = reverse("catalog:show-list")


def _login(client, role=Membership.Role.OWNER):
    membership = MembershipFactory(role=role)
    client.force_login(membership.user)
    return membership.tenant


def _date(show, price="1000.00", **fields):
    return make_gig(tenant=show.tenant, price=price, gig_fields={"show": show, **fields})


def test_totals_to_the_cent_with_an_option_a_cancelled_date_and_an_actual_cost():
    show = ShowFactory(**{f"tenant__{k}": v for k, v in TENANT_FIELDS.items()})
    signed = _date(show, "1000.10", status="signed")
    option = _date(show, "700.00", status="option")
    cancelled = _date(show, "900.00", status="cancelled")
    GigMemberFactory(gig=signed, cachet_amount="120.55")  # estimated: 174.80
    GigMemberFactory(gig=option, cachet_amount="80.00", actual_employer_cost="130.01")
    GigMemberFactory(gig=cancelled, cachet_amount="999.00")
    ExpenseFactory(gig=cancelled, amount="50.10")
    invoiced = issued_invoice(_date(show, "200.00", status="confirmed"))
    services.record_payment(invoiced, D("150.05"), invoiced.issue_date, "transfer")

    rows, total = services.show_totals(show.tenant, [show.pk])

    assert rows[show.pk] == {
        "dates": 3,
        "planned": D("1200.10"),
        "received": D("150.05"),
        "gross": D("200.55"),
        "employer_cost": D("304.81"),
        "spent": D("50.10"),
        "result": D("-204.86"),
        "estimated": True,
    }
    assert total == rows[show.pk]


def test_the_filter_keeps_the_shows_of_one_artist_and_their_total(client):
    tenant = _login(client)
    mine = ShowFactory(tenant=tenant, title="Solo", group_name="Jo2PLainp")
    other = ShowFactory(tenant=tenant, title="Fanfare", group_name="Les Autres")
    _date(mine, "300.00", status="signed")
    _date(other, "500.00", status="signed")

    response = client.get(URL, {"artiste": "Jo2PLainp"})

    assert list(response.context["object_list"]) == [mine]
    assert response.context["totals"]["planned"] == D("300.00")
    assert not client.get(URL, {"artiste": "Jo2PLainp", "q": "fanf"}).context["object_list"]


def test_a_member_sees_no_figure(client):
    show = ShowFactory(tenant=_login(client, Membership.Role.MEMBER))
    _date(show)

    html = client.get(URL).content.decode()

    assert show.title in html
    assert "Chiffres par spectacle" not in html


def test_another_tenant_adds_nothing(client):
    tenant = _login(client)
    ShowFactory(tenant=tenant)
    theirs = ShowFactory(group_name="Secret")
    _date(theirs, "4321.00", status="signed")

    response = client.get(URL)

    assert response.context["totals"]["planned"] == 0
    assert b"Secret" not in response.content and b"4321" not in response.content
    assert not client.get(URL, {"artiste": "Secret"}).context["object_list"]


def test_the_number_of_queries_does_not_grow_with_the_shows(client):
    tenant = _login(client)

    def count():
        with CaptureQueriesContext(connection) as queries:
            client.get(URL)
        return len(queries)

    def add():
        GigMemberFactory(gig=_date(ShowFactory(tenant=tenant)), cachet_amount="10.00")

    add()
    before = count()
    add()
    add()

    assert count() == before
