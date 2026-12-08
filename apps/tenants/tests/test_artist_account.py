"""The personal account of a team member: invitation, own space, removal. Never the management."""

import datetime
import re

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.accounts.factories import UserFactory
from apps.accounts.models import Membership, SignupInvitation, User
from apps.core.sentry import scrub_event
from apps.core.tests import isolation_registry
from apps.finance.models import ExpenseClaim
from apps.gigs.factories import GigFactory, GigMemberFactory

from .. import services
from ..factories import MembershipFactory, PersonFactory
from ..models import Person, PersonInvitation

pytestmark = pytest.mark.django_db

isolation_registry.mark_isolation_tested(PersonInvitation)

PASSWORD = "un-mot-de-passe-solide-42"
SIGNUP = {"new_password1": PASSWORD, "new_password2": PASSWORD}


def _artist(**fields):
    """A card already linked to an account."""
    user = fields.pop("user", None) or UserFactory()
    return PersonFactory(user=user, **fields)


def _on_gig(person):
    gig = GigFactory(tenant=person.tenant, date=timezone.localdate() + datetime.timedelta(days=3))
    GigMemberFactory(gig=gig, tenant=person.tenant, person=person, name=person.full_name)
    return gig


def _invite(person):
    return services.create_person_invitation(person, MembershipFactory(tenant=person.tenant).user)


def _link(invitation):
    return reverse("artist-invitation", args=[invitation.token])


def _action(name, person):
    return reverse(f"tenants:person-account-{name}", args=[person.pk])


# --- the owner's side ---------------------------------------------------------------------


def test_the_owner_invites_by_email_then_cancels(client):
    owner = MembershipFactory()
    person = PersonFactory(tenant=owner.tenant, email="Lea@Example.com")
    client.force_login(owner.user)

    client.post(_action("invite", person))
    client.post(_action("invite", person))  # sent again: only the last link works
    first, last = PersonInvitation.objects.order_by("pk")

    assert [m.to for m in mail.outbox] == [["lea@example.com"]] * 2
    assert _link(last) in mail.outbox[1].body
    assert not first.is_usable and last.is_usable
    assert "Invitation envoyée" in client.get(person.get_absolute_url()).content.decode()

    client.post(_action("cancel", person))
    last.refresh_from_db()
    assert not last.is_usable


def test_no_invitation_without_an_address(client):
    owner = MembershipFactory()
    person = PersonFactory(tenant=owner.tenant, email="")
    client.force_login(owner.user)

    client.post(_action("invite", person))

    assert not PersonInvitation.objects.exists() and not mail.outbox


def test_an_email_that_cannot_leave_says_so(client, monkeypatch):
    def fail(self, *args, **kwargs):
        raise OSError

    monkeypatch.setattr("django.core.mail.EmailMessage.send", fail)
    owner = MembershipFactory()
    person = PersonFactory(tenant=owner.tenant, email="a@example.com")
    client.force_login(owner.user)

    response = client.post(_action("invite", person), follow=True)

    assert "pas parti" in response.content.decode()


def test_a_manager_neither_invites_nor_removes(client):
    manager = MembershipFactory(role=Membership.Role.MEMBER)
    person = _artist(tenant=manager.tenant, email="a@example.com")
    client.force_login(manager.user)

    for name in ("invite", "cancel", "remove"):
        assert client.post(_action(name, person)).status_code == 403
    person.refresh_from_db()
    assert person.user and not PersonInvitation.objects.exists()


def test_tenant_b_touches_nothing_of_a_card_of_a(client):
    person = _artist(email="a@example.com")
    invitation = _invite(person)
    client.force_login(MembershipFactory().user)

    for name in ("invite", "cancel", "remove"):
        assert client.post(_action(name, person)).status_code == 404
    assert client.get(_action("remove", person)).status_code == 404
    invitation.refresh_from_db()
    assert invitation.is_usable


# --- the invitation page ------------------------------------------------------------------


def test_a_new_person_creates_their_account_without_any_membership(client):
    person = PersonFactory(email="a@example.com")
    invitation = _invite(person)

    assert client.get(_link(invitation)).status_code == 200
    response = client.post(_link(invitation), SIGNUP)

    person.refresh_from_db()
    assert response.url == reverse("my-space", args=[person.pk])
    assert person.user.email == "a@example.com" and not person.user.memberships.exists()
    assert client.get(response.url).status_code == 200
    assert client.get(_link(invitation)).status_code == 410  # used once


def test_an_existing_account_signs_in_then_joins(client):
    account = MembershipFactory().user  # owns another structure: allowed
    person = PersonFactory(email=account.email)
    invitation = _invite(person)

    assert "Se connecter" in client.get(_link(invitation)).content.decode()
    client.force_login(account)
    client.post(_link(invitation))

    person.refresh_from_db()
    assert person.user == account and account.memberships.count() == 1


def test_expired_cancelled_unknown_and_blocked_links_link_nothing(client):
    person = PersonFactory(email="a@example.com")
    invitation = _invite(person)
    PersonInvitation.objects.update(expires_at=timezone.now())
    assert client.post(_link(invitation), SIGNUP).status_code == 410
    invitation = _invite(person)
    services.cancel_person_invitations(person)
    assert client.post(_link(invitation), SIGNUP).status_code == 410
    assert client.get(reverse("artist-invitation", args=["inconnu"])).status_code == 404

    invitation = _invite(person)
    client.force_login(UserFactory())  # somebody else is signed in
    client.post(_link(invitation))
    person.refresh_from_db()
    assert person.user is None

    other = _artist(tenant=person.tenant)  # this address already has a card here
    other.user.email = "a@example.com"
    other.user.save()
    client.force_login(other.user)
    assert "ne peut pas être acceptée" in client.post(_link(invitation)).content.decode()
    person.refresh_from_db()
    assert person.user is None


# --- the artist's space -------------------------------------------------------------------


def test_my_space_has_the_same_screens_with_links_that_stay_inside(client):
    person = _artist()
    gig = _on_gig(person)
    client.force_login(person.user)

    assert client.get(reverse("my-spaces")).url == reverse("my-space", args=[person.pk])
    for url in (
        reverse("my-space", args=[person.pk]),
        reverse("my-space-gig", args=[person.pk, gig.pk]),
        reverse("my-expenses", args=[person.pk]),
    ):
        page = client.get(url)
        assert page.status_code == 200 and page["Cache-Control"] == "no-store"
        links = re.findall(
            r'(?:href|action)="(/(?:equipe|mon-espace)/[^"]*)"', page.content.decode()
        )
        assert links and all(link.startswith(f"/mon-espace/{person.pk}/") for link in links)
    ics = client.get(reverse("my-space-ics", args=[person.pk, gig.pk]))
    assert ics.status_code == 200


def test_the_artist_declares_an_expense(client):
    person = _artist()
    gig = _on_gig(person)
    client.force_login(person.user)

    response = client.post(
        reverse("my-expenses", args=[person.pk]),
        {
            "gig": gig.pk,
            "date": timezone.localdate().isoformat(),
            "category": "meal",
            "label": "Repas",
            "amount": "12.50",
        },
    )

    assert response.url == reverse("my-expenses", args=[person.pk])
    assert ExpenseClaim.objects.get().person == person


def test_one_card_per_structure(client):
    user = UserFactory()
    cards = [_artist(user=user), _artist(user=user)]
    client.force_login(user)

    page = client.get(reverse("my-spaces")).content.decode()

    assert all(card.tenant.name in page for card in cards)


def test_another_account_gets_404_everywhere(client):
    person = _artist()
    gig = _on_gig(person)
    colleague = _artist(tenant=person.tenant)
    client.force_login(colleague.user)

    for name, args in (
        ("my-space", []),
        ("my-space-gig", [gig.pk]),
        ("my-space-pdf", [gig.pk]),
        ("my-space-ics", [gig.pk]),
        ("my-space-contract", [gig.pk]),
        ("my-space-document", [gig.pk, 1]),
        ("my-expenses", []),
        ("my-expense-receipt", [1]),
    ):
        assert client.get(reverse(name, args=[person.pk, *args])).status_code == 404, name
    # Their own space, but a date they are not on.
    assert client.get(reverse("my-space-gig", args=[colleague.pk, gig.pk])).status_code == 404


def test_a_visitor_is_sent_to_the_sign_in_page(client):
    person = _artist()

    for url in (reverse("my-spaces"), reverse("my-space", args=[person.pk])):
        assert client.get(url).url.startswith(reverse("account_login"))


def test_an_artist_reaches_no_management_screen_and_creates_no_structure(client):
    person = _artist()
    client.force_login(person.user)

    for url in ("/", "/dates/", "/structure/", "/social/", "/exports/", person.get_absolute_url()):
        response = client.get(url)
        assert response.status_code == 302 and response.url == "/bienvenue/", url
    assert client.get("/bienvenue/").url == reverse("my-spaces")
    assert client.post("/bienvenue/", {"name": "Pirate"}).url == reverse("my-spaces")
    assert not person.user.memberships.exists()

    SignupInvitation.objects.create(email=person.user.email)
    assert client.get("/bienvenue/").status_code == 200


def test_a_secret_link_opens_for_a_signed_in_artist(client):
    person = _artist()
    services.enable_team_space(person)
    client.force_login(person.user)

    assert client.get(reverse("team-space", args=[person.access_token])).status_code == 200


# --- taking the account away --------------------------------------------------------------


def test_removing_the_account_cuts_access_and_deletes_the_orphan(client):
    owner = MembershipFactory()
    person = _artist(tenant=owner.tenant)
    services.enable_team_space(person)
    user = person.user
    artist = client.__class__()
    artist.force_login(user)
    client.force_login(owner.user)

    assert client.get(_action("remove", person)).status_code == 200
    client.post(_action("remove", person))

    person.refresh_from_db()
    assert person.user is None and person.access_token
    assert artist.get(reverse("my-space", args=[person.pk])).status_code == 302  # signed out
    assert not User.objects.filter(pk=user.pk).exists()


def test_an_account_used_elsewhere_is_kept():
    user = UserFactory()
    first, second = _artist(user=user), _artist(user=user)
    owner = MembershipFactory()
    own = _artist(user=owner.user)

    services.unlink_person_account(first)
    services.unlink_person_account(own)
    assert User.objects.filter(pk__in=[user.pk, owner.user.pk]).count() == 2

    services.purge_tenant(second.tenant)
    assert not User.objects.filter(pk=user.pk).exists()


def test_purging_a_structure_keeps_its_owner_who_is_an_artist_elsewhere():
    owner = MembershipFactory()
    _artist(user=owner.user)

    services.purge_tenant(owner.tenant)

    assert User.objects.filter(pk=owner.user.pk).exists()


def test_deleting_the_card_deletes_the_orphan_account(client):
    owner = MembershipFactory()
    person = _artist(tenant=owner.tenant)
    client.force_login(owner.user)

    client.post(reverse("tenants:person-delete", args=[person.pk]))

    assert not Person.objects.filter(pk=person.pk).exists()
    assert not User.objects.filter(pk=person.user_id).exists()


def test_the_invitation_token_never_goes_to_sentry():
    event = scrub_event({"url": "https://x.test/invitation-artiste/SECRET/"})

    assert "SECRET" not in event["url"]
