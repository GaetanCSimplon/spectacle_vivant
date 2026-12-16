"""Features of Collectif only: Paratge, Bòrd Artiste (accesses, space, expenses)."""

import pytest
from django.urls import reverse

from apps.accounts.factories import UserFactory
from apps.accounts.models import Membership
from apps.catalog.factories import ShowFactory
from apps.finance.models import ExpenseClaim
from apps.gigs.factories import GigFactory
from apps.radar import rules
from apps.tenants import services
from apps.tenants.factories import PersonFactory, TenantFactory
from apps.tenants.models import PersonInvitation, Tenant
from apps.tenants.plans import limit_reached, plan_rows

pytestmark = pytest.mark.django_db
Plan = Tenant.Plan


def _owner(client, plan, **fields):
    tenant = TenantFactory(plan=plan, **fields)
    user = UserFactory()
    Membership.objects.create(user=user, tenant=tenant, role=Membership.Role.OWNER)
    client.force_login(user)
    return tenant


def _invite_url(person):
    return reverse("tenants:person-account-invite", args=[person.pk])


@pytest.mark.parametrize("plan", [Plan.DECOUVERTE, Plan.PILOTAGE])
def test_paratge_is_refused_and_hidden_below_collectif(client, plan):
    tenant = _owner(client, plan)
    gig = GigFactory(tenant=tenant)
    show = ShowFactory(tenant=tenant)
    assert client.get(reverse("tenants:paratge")).status_code == 403
    assert client.post(reverse("catalog:show-funding", args=[show.pk]), {}).status_code == 403
    assert client.post(reverse("gigs:costs", args=[gig.pk]), {}).status_code == 403
    assert client.get(reverse("gigs:simulation", args=[gig.pk])).status_code == 403
    assert (
        reverse("tenants:paratge")
        not in client.get(reverse("tenants:person-list")).content.decode()
    )
    page = client.get(reverse("gigs:detail", args=[gig.pk])).content.decode()
    assert "paratge-levers" not in page and "Solde prévisionnel" not in page
    assert 'id="model-card"' not in client.get(show.get_absolute_url()).content.decode()


def test_collectif_gets_paratge(client):
    tenant = _owner(client, Plan.COLLECTIF)
    assert client.get(reverse("tenants:paratge")).status_code == 200
    assert reverse("tenants:paratge") in client.get(reverse("tenants:person-list")).content.decode()
    assert (
        'id="model-card"'
        in client.get(ShowFactory(tenant=tenant).get_absolute_url()).content.decode()
    )


def test_radar_keeps_its_rules_but_says_nothing_economic_in_pilotage(monkeypatch):
    calls = []
    monkeypatch.setattr(rules, "paratge_findings", lambda gig: calls.append(gig) or [])
    for plan, expected in ((Plan.PILOTAGE, 0), (Plan.COLLECTIF, 1)):
        gig = GigFactory(tenant=TenantFactory(plan=plan), price=100)
        calls.clear()
        rules.for_gig(gig, owner=True)
        assert len(calls) == expected, plan


@pytest.mark.parametrize("plan", [Plan.DECOUVERTE, Plan.PILOTAGE])
def test_no_artist_invitation_below_collectif(client, plan):
    tenant = _owner(client, plan)
    person = PersonFactory(tenant=tenant, email="lea@example.com")
    assert client.post(_invite_url(person)).status_code == 403
    assert not PersonInvitation.objects.exists()
    page = client.get(reverse("tenants:person-detail", args=[person.pk])).content.decode()
    assert "Inviter à créer son compte" not in page


def test_an_artist_of_a_structure_below_collectif_reaches_no_space(client):
    person = PersonFactory(user=UserFactory(), tenant=TenantFactory(plan=Plan.PILOTAGE))
    client.force_login(person.user)
    assert client.get(reverse("my-space", args=[person.pk])).status_code == 403
    assert client.get(reverse("my-expenses", args=[person.pk])).status_code == 403
    assert client.get(reverse("my-fees", args=[person.pk])).status_code == 403
    assert person.tenant.name not in client.get(reverse("my-spaces")).content.decode()
    person.refresh_from_db()
    assert person.user_id  # nothing is deleted


def test_in_pilotage_the_secret_link_shows_the_roadmap_but_refuses_expense_claims(client):
    tenant = TenantFactory(plan=Plan.PILOTAGE)
    person = PersonFactory(tenant=tenant)
    services.enable_team_space(person)
    space = client.get(reverse("team-space", args=[person.access_token]))
    assert space.status_code == 200
    assert "Déclarer une dépense" not in space.content.decode()
    expenses = reverse("team-expenses", args=[person.access_token])
    assert client.get(expenses).status_code == 403
    assert client.post(expenses, {}).status_code == 403
    assert not ExpenseClaim.objects.exists()


def test_in_collectif_the_secret_link_offers_expense_claims(client):
    person = PersonFactory(tenant=TenantFactory(plan=Plan.COLLECTIF))
    services.enable_team_space(person)
    assert (
        "Déclarer une dépense"
        in client.get(reverse("team-space", args=[person.access_token])).content.decode()
    )
    assert client.get(reverse("team-expenses", args=[person.access_token])).status_code == 200


def test_the_6th_access_is_refused_and_an_extra_one_lets_one_more_artist_in(client):
    tenant = _owner(client, Plan.COLLECTIF)  # the owner is the 1st
    for _ in range(4):
        PersonFactory(tenant=tenant, user=UserFactory())
    assert limit_reached(tenant, "accesses")
    assert limit_reached(tenant, "accesses", artist=True)
    person = PersonFactory(tenant=tenant, email="lea@example.com")
    client.post(_invite_url(person))
    assert not PersonInvitation.objects.exists()
    assert client.post(reverse("tenants:access"), {"email": "gest@example.com"}).status_code == 302

    tenant.extra_artist_accesses = 1
    tenant.save()
    assert limit_reached(tenant, "accesses")  # a manager still cannot
    assert not limit_reached(tenant, "accesses", artist=True)
    client.post(_invite_url(person))
    assert PersonInvitation.objects.filter(person=person).count() == 1
    assert dict((label, m) for label, _, m in plan_rows(tenant))["Accès (vous compris)"] == 6


def test_extra_accesses_of_another_structure_do_not_count():
    other = TenantFactory(plan=Plan.COLLECTIF, extra_artist_accesses=3)
    mine = TenantFactory(plan=Plan.COLLECTIF)
    PersonFactory(tenant=other, user=UserFactory())
    assert not limit_reached(mine, "accesses", artist=True)
    assert dict((label, m) for label, _, m in plan_rows(mine))["Accès (vous compris)"] == 5
