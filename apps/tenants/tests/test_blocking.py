"""A structure whose subscription ended: the data stays, every door closes."""

import pytest
from django.core import mail
from django.urls import reverse

from apps.accounts.factories import UserFactory
from apps.accounts.models import Membership
from apps.addressbook import services as addressbook_services
from apps.addressbook.factories import PromoterFactory
from apps.gigs.factories import GigFactory
from apps.roadmaps import tour_requests
from apps.roadmaps.factories import RoadmapFactory
from apps.tenants.billing import is_blocked
from apps.tenants.factories import PersonFactory, TenantFactory

pytestmark = pytest.mark.django_db

ENDED = {"plan_offered": False, "subscription_status": "canceled"}


def _login(client, role=Membership.Role.OWNER, **fields):
    tenant = TenantFactory(**fields)
    user = UserFactory()
    Membership.objects.create(user=user, tenant=tenant, role=role)
    client.force_login(user)
    return tenant


def test_who_is_blocked():
    assert is_blocked(TenantFactory(**ENDED))
    assert is_blocked(TenantFactory(plan_offered=False, subscription_status="unpaid"))
    assert not is_blocked(TenantFactory(plan_offered=True, subscription_status="canceled"))
    assert not is_blocked(TenantFactory(plan_offered=False, subscription_status="past_due"))
    assert not is_blocked(TenantFactory(plan_offered=False, subscription_status=""))


def test_the_owner_is_sent_to_the_account_page_except_for_data_and_logout(client):
    _login(client, **ENDED)
    for url in (reverse("tenants:profile"), reverse("tenants:settings"), reverse("gigs:list")):
        response = client.get(url)
        assert response.status_code == 302 and response.url == reverse("tenants:account")
    assert client.post(reverse("gigs:list")).url == reverse("tenants:account")
    for name in ("tenants:account", "tenants:data-export", "tenants:delete"):
        assert client.get(reverse(name)).status_code == 200
    assert client.get(reverse("account_logout")).status_code == 200


def test_a_manager_gets_an_explanation(client):
    _login(client, role=Membership.Role.MEMBER, **ENDED)
    response = client.get(reverse("tenants:profile"))
    assert response.status_code == 403
    assert "abonnement" in response.content.decode()


def test_an_offered_or_paying_structure_is_never_blocked(client):
    _login(client, plan_offered=True, subscription_status="canceled")
    assert client.get(reverse("tenants:profile")).status_code == 200
    other = _login(client, plan_offered=False, subscription_status="active")
    assert client.get(reverse("tenants:profile")).status_code == 200
    assert other.pk


def test_the_secret_links_of_a_blocked_structure_answer_404(client):
    blocked, free = TenantFactory(**ENDED), TenantFactory()
    user = UserFactory()
    urls = {}
    for tenant, label in ((blocked, "blocked"), (free, "free")):
        roadmap = RoadmapFactory(
            gig=GigFactory(tenant=tenant), token=f"token-{label}", is_published=True
        )
        person = PersonFactory(tenant=tenant, access_token=f"person-{label}")
        promoter = PromoterFactory(tenant=tenant)
        invitation = addressbook_services.create_invitation(promoter, user)
        request = tour_requests.create_request(roadmap.gig, user)
        urls[label] = [
            reverse("roadmap-public", args=[roadmap.token]),
            reverse("roadmap-public-pdf", args=[roadmap.token]),
            reverse("team-space", args=[person.access_token]),
            reverse("promoter-form-public", args=[invitation.token]),
            reverse("tour-form-public", args=[request.token]),
        ]
    for url in urls["blocked"]:
        assert client.get(url).status_code == 404, url
    for url in urls["free"]:
        assert client.get(url).status_code == 200, url


def test_the_space_of_an_artist_account_is_closed(client):
    user = UserFactory()
    person = PersonFactory(tenant=TenantFactory(**ENDED), user=user)
    client.force_login(user)
    assert client.get(reverse("my-space", args=[person.pk])).status_code == 404
    assert client.get(reverse("my-spaces")).status_code == 200


def test_the_data_is_kept(client):
    tenant = TenantFactory(**ENDED)
    gig = GigFactory(tenant=tenant)
    client.get(reverse("tenants:profile"))
    gig.refresh_from_db()
    assert gig.tenant == tenant


def test_the_reminder_goes_to_the_owner_only(client):
    from apps.tenants.billing import send_trial_reminder

    tenant = _login(client, plan_offered=False)
    owner = tenant.memberships.get().user
    Membership.objects.create(user=UserFactory(), tenant=tenant, role=Membership.Role.MEMBER)
    assert send_trial_reminder(tenant, "https://app.test/structure/compte/")
    assert mail.outbox[0].to == [owner.email]
    assert "https://app.test/structure/compte/" in mail.outbox[0].body
    assert not send_trial_reminder(TenantFactory(), "https://app.test/")  # no owner
