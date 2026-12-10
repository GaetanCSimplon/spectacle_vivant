"""Features of Pilotage and Collectif: Découverte gets a 403 and no entry, Pilotage gets in."""

import pytest
from django.urls import reverse

from apps.accounts.factories import UserFactory
from apps.accounts.models import Membership
from apps.gigs.factories import GigFactory
from apps.radar import rules
from apps.roadmaps import services
from apps.roadmaps.factories import RoadmapFactory
from apps.tenants.factories import TenantFactory
from apps.tenants.models import Tenant

pytestmark = pytest.mark.django_db
Plan = Tenant.Plan


def _setup(client, plan):
    tenant = TenantFactory(plan=plan)
    user = UserFactory()
    Membership.objects.create(user=user, tenant=tenant, role=Membership.Role.OWNER)
    client.force_login(user)
    return tenant, GigFactory(tenant=tenant)


def _urls(gig):
    return [
        reverse("radar:radar"),
        reverse("radar:button"),
        reverse("radar:panel"),
        reverse("tenants:social"),
        reverse("tenants:social-export"),
        reverse("tenants:contract-clauses"),
        reverse("export"),
        reverse("export-csv", args=["factures"]),
        reverse("gigs:calendar-export"),
        reverse("gigs:ical", args=[gig.pk]),
        reverse("roadmaps:editor", args=[gig.pk]),  # no roadmap yet: nothing to read
    ]


def test_decouverte_is_refused_everywhere(client):
    _, gig = _setup(client, Plan.DECOUVERTE)
    for url in _urls(gig):
        assert client.get(url).status_code == 403, url


def test_pilotage_gets_in(client):
    _, gig = _setup(client, Plan.PILOTAGE)
    for url in _urls(gig):
        assert client.get(url).status_code != 403, url


def test_decouverte_does_not_see_the_entries(client):
    _, gig = _setup(client, Plan.DECOUVERTE)
    page = client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()
    for name in ("radar-button", reverse("tenants:social"), reverse("gigs:ical", args=[gig.pk])):
        assert name not in page
    assert "Disponible avec Pilotage" in page


def test_radar_sees_nothing_in_decouverte():
    gig = GigFactory(tenant=TenantFactory(plan=Plan.DECOUVERTE), price=0)
    assert rules.for_gig(gig) == []
    assert rules.for_action("contract_send", gig) == []
    assert rules.tenant_findings(gig.tenant) == []


def test_an_existing_roadmap_stays_readable_and_its_public_link_works(client):
    tenant, gig = _setup(client, Plan.DECOUVERTE)
    roadmap = RoadmapFactory(gig=gig)
    services.publish(roadmap)
    assert client.get(reverse("roadmaps:editor", args=[gig.pk])).status_code == 200
    assert client.get(reverse("roadmaps:pdf", args=[gig.pk])).status_code == 200
    assert client.get(reverse("roadmap-public", args=[roadmap.token])).status_code == 200
    # nothing can be changed or shared again
    assert client.post(reverse("roadmaps:notes", args=[gig.pk]), {"notes": "x"}).status_code == 403
    assert client.post(reverse("roadmaps:share", args=[gig.pk, "activer"])).status_code == 403
    # but the link can still be stopped
    assert client.post(reverse("roadmaps:share", args=[gig.pk, "arreter"])).status_code == 302
    roadmap.refresh_from_db()
    assert not roadmap.is_published
