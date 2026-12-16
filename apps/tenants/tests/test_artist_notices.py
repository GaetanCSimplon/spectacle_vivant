"""ART-04: banners in the artist's space, and ART-01: the "Ouvrir dans…" links."""

from datetime import time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.gigs import services as gig_services
from apps.gigs.factories import GigFactory
from apps.gigs.models import Gig
from apps.roadmaps import services as roadmap_services
from apps.roadmaps.models import Lodging, RoadmapSlot
from apps.tenants import notices, services
from apps.tenants.factories import MembershipFactory, PersonFactory
from apps.tenants.models import ArtistNotice

pytestmark = pytest.mark.django_db


def _date(days=10):
    person = PersonFactory()
    services.enable_team_space(person)
    gig = GigFactory(tenant=person.tenant, date=timezone.localdate() + timedelta(days=days))
    roadmap_services.add_team_member(gig, person)
    return person, gig


def _kinds():
    return sorted(ArtistNotice.objects.values_list("kind", flat=True))


def test_cancellation_shows_a_banner_until_closed(client):
    person, gig = _date()
    gig_services.change_status(gig, Gig.Status.CANCELLED)
    space = reverse("team-space", args=[person.access_token])
    notice = ArtistNotice.objects.get()

    assert ">Date annulée</h2>" in client.get(space).content.decode()
    url = reverse("team-space-notice", args=[person.access_token, notice.pk])
    assert client.get(url).status_code == 405
    assert client.post(url).status_code == 302
    assert ">Date annulée</h2>" not in client.get(space).content.decode()


def test_reactivation_removes_the_unread_banner():
    _person, gig = _date()
    gig_services.change_status(gig, Gig.Status.CANCELLED)
    gig_services.reactivate_gig(gig)
    assert _kinds() == []


def test_past_date_tells_nobody():
    _person, gig = _date(days=-1)
    gig_services.change_status(gig, Gig.Status.CANCELLED)
    assert _kinds() == []


def test_only_real_changes_of_times_and_lodgings_are_told_once():
    _person, gig = _date()
    roadmap = roadmap_services.get_or_create_roadmap(gig)
    with notices.watching(gig):
        pass
    assert _kinds() == []

    with notices.watching(gig):
        slot = RoadmapSlot.objects.create(tenant=gig.tenant, roadmap=roadmap, time=time(18))
    with notices.watching(gig):
        slot.time = time(19)
        slot.save()
    with notices.watching(gig):
        Lodging.objects.create(tenant=gig.tenant, roadmap=roadmap, name="Hôtel")
    assert _kinds() == ["lodging", "schedule"]


def test_the_roadmap_editor_tells_the_team(client):
    _person, gig = _date()
    owner = MembershipFactory(tenant=gig.tenant).user
    client.force_login(owner)
    url = reverse("roadmaps:item-add", args=[gig.pk, "creneaux"])
    client.post(url, {"kind": "arrival", "time": "17:00"})
    assert _kinds() == ["schedule"]


def test_another_person_cannot_close_my_banner(client):
    _person, gig = _date()
    other = PersonFactory(tenant=gig.tenant)
    services.enable_team_space(other)
    gig_services.change_status(gig, Gig.Status.CANCELLED)
    notice = ArtistNotice.objects.get()
    url = reverse("team-space-notice", args=[other.access_token, notice.pk])

    assert client.post(url).status_code == 404
    notice.refresh_from_db()
    assert notice.read_at is None


def test_open_in_links_carry_the_whole_address(client):
    person, gig = _date()
    venue = gig.venue
    venue.address, venue.postal_code, venue.city = "3 rue A/B & Co", "34000", "Montpellier"
    venue.save()
    roadmap_services.get_or_create_roadmap(gig)
    page = client.get(
        reverse("team-space-gig", args=[person.access_token, gig.pk])
    ).content.decode()

    encoded = "3%20rue%20A%2FB%20%26%20Co%2C%2034000%20Montpellier"
    for start in (
        "https://waze.com/ul?q=",
        "https://maps.apple.com/?q=",
        "https://www.openstreetmap.org/search?query=",
        "https://www.google.com/maps/search/?api=1&amp;query=",
    ):
        assert start + encoded in page
