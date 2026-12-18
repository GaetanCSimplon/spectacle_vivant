"""Inviting, listing and removing managers (« Ma structure › Accès »)."""

import smtplib
from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services
from apps.accounts.factories import UserFactory
from apps.accounts.models import AccessInvitation, Membership, User
from apps.core.sentry import scrub_event
from apps.tenants.factories import MembershipFactory
from apps.tenants.models import Tenant

pytestmark = pytest.mark.django_db

EMAIL = "gestion@example.com"
PASSWORD = {"new_password1": "un-mot-de-passe-solide", "new_password2": "un-mot-de-passe-solide"}


@pytest.fixture
def owner():
    return MembershipFactory(tenant__name="Compagnie A")


def _invite(owner, email=EMAIL):
    return services.create_access_invitation(owner.tenant, owner.user, email)


def _url(invitation):
    return reverse("access-invitation", args=[invitation.token])


def test_owner_invites_by_email(client, owner):
    client.force_login(owner.user)

    client.post(reverse("tenants:access"), {"email": " Gestion@Example.com "})

    invitation = AccessInvitation.objects.get()
    assert (invitation.tenant, invitation.email) == (owner.tenant, EMAIL)
    assert mail.outbox[0].to == [EMAIL]
    assert _url(invitation) in mail.outbox[0].body
    page = client.get(reverse("tenants:access")).content.decode()
    assert EMAIL in page
    assert invitation.token not in page  # the link is only in the e-mail


def test_inviting_again_cancels_the_previous_link(owner):
    first = _invite(owner)
    second = _invite(owner)

    first.refresh_from_db()
    assert not first.is_usable
    assert second.is_usable


def test_address_already_in_a_structure_is_refused(client, owner):
    other = MembershipFactory()
    client.force_login(owner.user)

    client.post(reverse("tenants:access"), {"email": other.user.email.upper()})

    assert not AccessInvitation.objects.exists()
    assert not mail.outbox


def test_mail_failure_is_not_an_error_page(client, owner, monkeypatch):
    def fail(*args, **kwargs):
        raise smtplib.SMTPException

    monkeypatch.setattr("django.core.mail.EmailMessage.send", fail)
    client.force_login(owner.user)

    response = client.post(reverse("tenants:access"), {"email": EMAIL}, follow=True)

    assert response.status_code == 200
    assert "n&#x27;est pas parti" in response.content.decode()


def test_invited_person_creates_an_account_without_a_structure_of_their_own(
    client, owner, settings
):
    settings.SIGNUP_REQUIRES_INVITATION = True
    invitation = _invite(owner)
    response = client.get(_url(invitation))
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"

    response = client.post(_url(invitation), PASSWORD)

    assert response.url == reverse("home")
    user = User.objects.get(email=EMAIL)
    membership = user.memberships.get()
    assert (membership.tenant, membership.role) == (owner.tenant, Membership.Role.MEMBER)
    assert Tenant.objects.count() == 1
    assert EmailAddress.objects.get(user=user).verified
    assert client.get(reverse("home")).status_code == 200
    assert client.get(_url(invitation)).status_code == 410  # used once


def test_weak_password_creates_nothing(client, owner):
    invitation = _invite(owner)

    response = client.post(_url(invitation), {"new_password1": "123", "new_password2": "123"})

    assert response.status_code == 200
    assert not User.objects.filter(email=EMAIL).exists()


@pytest.mark.parametrize(
    "closed",
    [
        {"expires_at": timezone.now() - timedelta(minutes=1)},
        {"revoked_at": timezone.now()},
        {"accepted_at": timezone.now()},
    ],
)
def test_closed_link_is_refused(client, owner, closed):
    invitation = _invite(owner)
    AccessInvitation.objects.filter(pk=invitation.pk).update(**closed)

    assert client.post(_url(invitation), PASSWORD).status_code == 410
    assert not User.objects.filter(email=EMAIL).exists()


def test_unknown_token_is_404(client):
    assert client.get(reverse("access-invitation", args=["inconnu"])).status_code == 404


def test_existing_account_signs_in_then_joins(client, owner):
    user = UserFactory(email=EMAIL, access_removed=True)
    invitation = _invite(owner)
    assert "Se connecter" in client.get(_url(invitation)).content.decode()
    client.post(_url(invitation), PASSWORD)  # no password change without signing in
    assert not user.memberships.exists()

    client.force_login(user)
    assert "Rejoindre" in client.get(_url(invitation)).content.decode()
    assert not user.memberships.exists()  # a GET changes nothing
    client.post(_url(invitation))

    user.refresh_from_db()
    assert user.memberships.get().tenant == owner.tenant
    assert not user.access_removed


def test_another_signed_in_account_cannot_use_the_link(client, owner):
    invitation = _invite(owner)
    stranger = UserFactory()
    client.force_login(stranger)

    client.post(_url(invitation), PASSWORD)

    assert not stranger.memberships.exists()
    assert not User.objects.filter(email=EMAIL).exists()


def test_address_that_joined_a_structure_meanwhile_is_refused(client, owner):
    invitation = _invite(owner)
    user = MembershipFactory(user__email=EMAIL).user
    client.force_login(user)

    client.post(_url(invitation))

    assert user.memberships.count() == 1


def test_owner_cancels_an_invitation(client, owner):
    invitation = _invite(owner)
    client.force_login(owner.user)

    client.post(reverse("tenants:access-revoke", args=[invitation.pk]))

    invitation.refresh_from_db()
    assert not invitation.is_usable


def test_manager_gets_403_everywhere(client, owner):
    manager = MembershipFactory(tenant=owner.tenant, role=Membership.Role.MEMBER)
    colleague = MembershipFactory(tenant=owner.tenant, role=Membership.Role.MEMBER)
    invitation = _invite(owner)
    client.force_login(manager.user)

    assert client.get(reverse("tenants:access")).status_code == 403
    assert client.post(reverse("tenants:access"), {"email": "x@example.com"}).status_code == 403
    for name, pk in (("access-revoke", invitation.pk), ("access-remove", colleague.pk)):
        assert client.post(reverse(f"tenants:{name}", args=[pk])).status_code == 403
    invitation.refresh_from_db()
    assert invitation.is_usable
    assert AccessInvitation.objects.count() == 1
    assert Membership.objects.filter(pk=colleague.pk).exists()


def test_owner_cannot_be_removed(client, owner):
    client.force_login(owner.user)

    response = client.post(reverse("tenants:access-remove", args=[owner.pk]))

    assert response.status_code == 404
    assert Membership.objects.filter(pk=owner.pk).exists()


def test_removed_manager_loses_access_and_cannot_create_a_structure(client, owner):
    manager = MembershipFactory(tenant=owner.tenant, role=Membership.Role.MEMBER)
    client.force_login(owner.user)
    url = reverse("tenants:access-remove", args=[manager.pk])
    assert client.get(url).status_code == 200
    assert Membership.objects.filter(pk=manager.pk).exists()  # a GET only asks
    client.post(url)

    client.force_login(User.objects.get(pk=manager.user_id))

    assert client.get(reverse("gigs:list")).url == reverse("tenants-onboarding")
    page = client.get(reverse("tenants-onboarding")).content.decode()
    assert "plus accès à aucune structure" in page
    response = client.post(reverse("tenants-onboarding"), {"name": "Nouvelle"})
    assert response.status_code == 403
    assert Tenant.objects.count() == 1


def test_sentry_masks_the_token():
    event = {"url": "https://app.bordpro.fr/invitation/SECRET/"}
    assert "SECRET" not in scrub_event(event)["url"]


def test_access_page_is_one_table_with_actions(client, owner):
    manager = MembershipFactory(tenant=owner.tenant, role=Membership.Role.MEMBER)
    _invite(owner)
    client.force_login(owner.user)
    page = client.get(reverse("tenants:access")).content.decode()
    assert page.count("data-table") == 1
    assert manager.user.email in page and EMAIL in page
    assert "Invitation envoyée, valable jusqu" in page
    assert reverse("tenants:access-remove", args=[manager.pk]) in page
    assert reverse("tenants:access-remove", args=[owner.pk]) not in page
    assert "Annuler l'invitation" in page
    assert page.count("btn-primary") == 1  # only « Envoyer l'invitation »
