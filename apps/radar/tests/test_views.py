import datetime

import pytest
from django.urls import reverse

from apps.gigs.factories import GigFactory
from apps.tenants.factories import MembershipFactory

pytestmark = pytest.mark.django_db


def test_the_page_requires_a_login(client):
    response = client.get(reverse("radar:radar"))

    assert response.status_code == 302


def test_the_page_lists_the_findings_with_a_way_to_correct(client):
    membership = MembershipFactory()
    client.force_login(membership.user)
    gig = GigFactory(tenant=membership.tenant, price="0.00")

    content = client.get(reverse("radar:radar")).content.decode()

    assert "Ce qui coince" in content
    assert "Important" in content  # the structure has no SIRET
    assert "Le prix de cession n&#x27;est pas renseigné" in content
    assert f"{gig.date:%d/%m/%Y} : " not in content  # the date is in the card title, not repeated
    assert "Ma structure : le SIRET" not in content  # the card title says it
    assert reverse("gigs:price", args=[gig.pk]) in content
    assert "Pourquoi cette alerte ?" in content


def test_another_structure_sees_none_of_it(client):
    mine = MembershipFactory()
    GigFactory(tenant=mine.tenant, price="0.00", promoter__name="Mairie secrète")
    other = MembershipFactory()
    client.force_login(other.user)

    content = client.get(reverse("radar:radar")).content.decode()

    assert "Mairie secrète" not in content


def test_the_navigation_links_to_radar(client):
    membership = MembershipFactory()
    client.force_login(membership.user)

    content = client.get(reverse("home")).content.decode()

    assert reverse("radar:radar") in content


def test_the_date_page_shows_what_sticks_on_that_date_only(client):
    membership = MembershipFactory(tenant__licence_exempt=True)
    client.force_login(membership.user)
    gig = GigFactory(tenant=membership.tenant, price="0.00")
    ok = GigFactory(tenant=membership.tenant, venue__city="Pau", promoter__siret="12345678901234")

    content = client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()
    clean = client.get(reverse("gigs:detail", args=[ok.pk])).content.decode()

    assert "Le prix de cession n&#x27;est pas renseigné" in content
    assert "Le prix de cession n&#x27;est pas renseigné" not in clean


def test_a_past_or_cancelled_date_shows_no_radar_block(client):
    membership = MembershipFactory()
    client.force_login(membership.user)
    past = GigFactory(
        tenant=membership.tenant,
        price="0.00",
        date=datetime.date.today() - datetime.timedelta(days=3),
    )
    cancelled = GigFactory(tenant=membership.tenant, price="0.00", status="cancelled")

    for gig in (past, cancelled):
        content = client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()
        assert "Le prix de cession n&#x27;est pas renseigné" not in content


def test_the_list_marks_a_date_with_points_to_look_at(client):
    membership = MembershipFactory(tenant__licence_exempt=True)
    client.force_login(membership.user)
    GigFactory(tenant=membership.tenant, price="0.00", promoter__siret="12345678901234")

    content = client.get(reverse("gigs:list")).content.decode()

    assert "2 points à regarder" in content
    assert "n&#x27;a ni adresse ni ville" in content


def test_the_page_groups_by_date_with_the_structure_first_and_one_main_button(client):
    membership = MembershipFactory()  # no SIRET nor bank details: several findings
    client.force_login(membership.user)
    late = GigFactory(
        tenant=membership.tenant,
        price="0.00",
        date=datetime.date.today() + datetime.timedelta(days=60),
    )
    soon = GigFactory(
        tenant=membership.tenant,
        price="0.00",
        date=datetime.date.today() + datetime.timedelta(days=30),
    )

    response = client.get(reverse("radar:radar"))
    content = response.content.decode()
    groups = response.context["groups"]

    assert [g for g, _found in groups] == [None, soon, late]
    assert response.context["dates_count"] == 2
    assert response.context["primary"].severity == "important"
    assert content.count("btn-primary") == 1


def test_a_member_sees_the_page_too(client):
    membership = MembershipFactory(role="member")
    client.force_login(membership.user)

    assert client.get(reverse("radar:radar")).status_code == 200
