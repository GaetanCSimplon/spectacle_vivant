import datetime

import pytest
from django.urls import reverse

from apps.roadmaps.factories import RoadmapFactory
from apps.tenants.factories import MembershipFactory

from ..factories import GigFactory
from ..models import Gig

pytestmark = pytest.mark.django_db

TODAY = datetime.date.today()


def _login(client):
    membership = MembershipFactory()
    client.force_login(membership.user)
    return membership.tenant


def test_list_requires_login(client):
    response = client.get(reverse("gigs:list"))

    assert response.status_code == 302
    assert response.url.startswith(reverse("account_login"))


def test_empty_list_invites_to_create_a_gig(client):
    _login(client)

    response = client.get(reverse("gigs:list"))

    assert response.status_code == 200
    assert "pas encore de date" in response.content.decode()


def test_list_splits_upcoming_and_past_gigs_in_order(client):
    tenant = _login(client)
    later = GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=30))
    sooner = GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=5))
    today = GigFactory(tenant=tenant, date=TODAY)
    recent = GigFactory(tenant=tenant, date=TODAY - datetime.timedelta(days=5))
    old = GigFactory(tenant=tenant, date=TODAY - datetime.timedelta(days=90))

    response = client.get(reverse("gigs:list"))

    assert list(response.context["upcoming_gigs"]) == [today, sooner, later]
    assert list(response.context["past_gigs"]) == [recent, old]


def test_list_does_not_show_other_tenants_gigs(client):
    tenant = _login(client)
    mine = GigFactory(tenant=tenant)
    other = GigFactory(show__title="Spectacle secret de B")

    response = client.get(reverse("gigs:list"))

    assert list(response.context["object_list"]) == [mine]
    assert other.show.title not in response.content.decode()
    assert response.status_code == 200


# --- table, chips and groups -------------------------------------------------


def _chips(response):
    return {str(chip["label"]): chip["count"] for chip in response.context["status_chips"]}


def test_the_chips_count_the_dates_of_this_tenant_only(client):
    tenant = _login(client)
    GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=3))
    GigFactory(tenant=tenant, status=Gig.Status.CONFIRMED)
    GigFactory(status=Gig.Status.SIGNED)  # another structure

    chips = _chips(client.get(reverse("gigs:list")))

    assert (chips["Toutes"], chips["Options"], chips["Confirmées"], chips["Signées"]) == (
        2,
        1,
        1,
        0,
    )
    assert "Annulées" not in chips


def test_the_chips_follow_the_show_filter_but_not_the_status_chip(client):
    tenant = _login(client)
    kept = GigFactory(tenant=tenant, status=Gig.Status.CONFIRMED)
    GigFactory(tenant=tenant, show=kept.show, status=Gig.Status.CANCELLED)
    GigFactory(tenant=tenant)  # another show

    response = client.get(reverse("gigs:list"), {"show": kept.show.pk, "status": "confirmed"})

    chips = _chips(response)
    assert (chips["Toutes"], chips["Confirmées"], chips["Options"], chips["Annulées"]) == (
        2,
        1,
        0,
        1,
    )
    assert response.context["gig_count"] == 1


def test_the_attention_chip_keeps_the_upcoming_dates_radar_has_something_to_say_about(client):
    tenant = _login(client)
    soon = TODAY + datetime.timedelta(days=30)
    flagged = GigFactory(
        tenant=tenant,
        date=soon,
        price="0.00",
        venue__city="Sète",
        promoter__siret="12345678901234",
    )
    GigFactory(
        tenant=tenant,
        date=soon,
        venue__city="Sète",
        promoter__siret="12345678901234",
        show__artists_count=1,  # a healthy date for Paratge too
        show__artist_fee=0,
    )
    GigFactory(tenant=tenant, date=TODAY - datetime.timedelta(days=30), price="0.00")  # past

    response = client.get(reverse("gigs:list"), {"status": "attention"})

    assert list(response.context["object_list"]) == [flagged]
    assert _chips(response)["À regarder"] == 1
    assert response.context["gig_count"] == 1
    content = response.content.decode()
    assert content.count('<tr id="gig-') == 1
    assert "Le prix de cession n" in content  # the short alert, without "Organisateur, date :"
    assert f"{flagged.promoter.name}, {soon:%d/%m/%Y} :" not in content


def test_each_group_is_titled_with_its_number_of_lines(client):
    tenant = _login(client)
    GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=3), price="1200.50")
    GigFactory(tenant=tenant, date=TODAY - datetime.timedelta(days=3))
    GigFactory(tenant=tenant, status=Gig.Status.CANCELLED)

    content = client.get(reverse("gigs:list")).content.decode()

    assert content.count('<tr id="gig-') == 3
    assert content.count("1 date\n") + content.count("1 date<") == 3
    assert "1\xa0200,50 €" in content


# --- roadmap shortcut --------------------------------------------------------


def _calendar_page(client, gig):
    """The calendar keeps the full cards (price, terms, roadmap shortcut) for its month."""
    url = reverse("gigs:calendar")
    return client.get(url, {"mois": f"{gig.date:%Y-%m}"}).content.decode()


def _roadmap_links(content, gig):
    editor = reverse("roadmaps:editor", args=[gig.pk])
    return content.count(f'href="{editor}"'), content.count(f'href="{editor}#partage"')


def test_each_gig_links_to_its_roadmap_and_its_sharing(client):
    tenant = _login(client)
    gig = GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=3))

    content = _calendar_page(client, gig)

    assert _roadmap_links(content, gig) == (1, 1)


def test_the_switch_says_whether_the_roadmap_is_shared(client):
    tenant = _login(client)
    shared = GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=3))
    RoadmapFactory(gig=shared, is_published=True, token="a-secret-token")
    gig = shared
    GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=3))  # no roadmap yet
    stopped = GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=3))
    RoadmapFactory(gig=stopped, is_published=False)

    content = _calendar_page(client, gig)

    assert content.count("Non partagée") == 2
    assert content.count("Partagée") == 1


def test_the_secret_link_never_appears_in_the_list(client):
    tenant = _login(client)
    gig = GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=3))
    RoadmapFactory(gig=gig, is_published=True, token="a-secret-token")

    content = _calendar_page(client, gig)

    assert "a-secret-token" not in content


def test_a_cancelled_gig_has_no_roadmap_shortcut(client):
    tenant = _login(client)
    gig = GigFactory(tenant=tenant, status=Gig.Status.CANCELLED)

    content = _calendar_page(client, gig)

    assert _roadmap_links(content, gig) == (0, 0)


def test_the_shortcut_does_not_show_on_the_home_page(client):
    tenant = _login(client)
    gig = GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=3))

    content = client.get(reverse("home")).content.decode()

    assert "Non partagée" not in content
    assert _roadmap_links(content, gig)[1] == 0


def test_the_calendar_keeps_the_shortcut(client):
    tenant = _login(client)
    gig = GigFactory(tenant=tenant, date=TODAY + datetime.timedelta(days=3))

    content = _calendar_page(client, gig)

    assert "Non partagée" in content


def test_the_shortcut_of_another_tenant_is_never_shown(client):
    _login(client)
    other = gig = GigFactory(date=TODAY + datetime.timedelta(days=3))
    RoadmapFactory(gig=other, is_published=True, token="other-secret")

    content = _calendar_page(client, gig)

    assert reverse("roadmaps:editor", args=[other.pk]) not in content
    assert "other-secret" not in content
