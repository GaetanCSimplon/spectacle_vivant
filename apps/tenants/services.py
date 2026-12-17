import logging
import secrets
from datetime import timedelta

import stripe
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.mail import EmailMessage
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts.models import Membership, User
from apps.accounts.services import INVITATION_DAYS, CannotJoin
from apps.addressbook.models import Contact, Promoter, Venue
from apps.catalog.models import Show
from apps.documents.models import Contract, Invoice, Quote
from apps.finance.models import Expense, Payment
from apps.gigs.models import Gig

from .billing import cancel_subscription, open_link, resume_renewal, start_discovery, stop_renewal
from .data_export import stored_files
from .models import Person, PersonInvitation, Tenant

logger = logging.getLogger(__name__)

DELETION_GRACE_DAYS = 30


def create_tenant_for_user(user, **tenant_fields):
    """Create a Tenant and make `user` its owner, atomically.

    With subscriptions on, it starts in Découverte; Stripe being down never stops the sign-up.
    """
    if settings.SUBSCRIPTIONS_ENABLED:
        tenant_fields |= {"plan": Tenant.Plan.DECOUVERTE, "plan_offered": False}
    with transaction.atomic():
        tenant = Tenant.objects.create(**tenant_fields)
        Membership.objects.create(user=user, tenant=tenant, role=Membership.Role.OWNER)
    if settings.SUBSCRIPTIONS_ENABLED:
        _call_stripe(start_discovery, tenant, user.email)
    return tenant


def _call_stripe(action, tenant, *args):
    """Run a billing action; False if Stripe failed. Only the type is logged (no personal data)."""
    try:
        action(tenant, *args)
    except stripe.StripeError as error:
        logger.error("Stripe %s failed (%s).", action.__name__, type(error).__name__)
        return False
    return True


def invoice_gaps(tenant):
    """What the structure still has to fill in to issue a quote or an invoice (labels)."""
    gaps = []
    if not tenant.name.strip():
        gaps.append(_("le nom"))
    if not tenant.siret.strip():
        gaps.append(_("le SIRET"))
    if not (tenant.address.strip() or tenant.city.strip()):
        gaps.append(_("l'adresse"))
    if not tenant.iban.strip():
        gaps.append(_("l'IBAN"))
    if not tenant.bic.strip():
        gaps.append(_("le BIC"))
    return gaps


# --- personal space of a team member (a secret link, no account) ------------------------------

RECENT_DAYS = 30


def enable_team_space(person):
    """Give the person a personal link (a brand-new secret: a revoked one never comes back)."""
    person.access_token = secrets.token_urlsafe(32)
    person.save(update_fields=["access_token"])


def disable_team_space(person):
    person.access_token = ""
    person.save(update_fields=["access_token"])


def person_for_token(token):
    """The person a personal link belongs to, or None. An empty token never matches anybody."""
    if not token:
        return None
    return open_link(Person.objects.filter(access_token=token).select_related("tenant").first())


def _gigs_of(person):
    return (
        Gig.objects.filter(tenant=person.tenant, members__person=person)
        .select_related("show", "venue")
        .distinct()
    )


def team_space_gigs(person):
    """The dates the person may open: those where they are on the team of the roadmap (picked
    from the team, so they are linked to their card). A cancelled date gives access to nothing."""
    return _gigs_of(person).exclude(status=Gig.Status.CANCELLED)


def team_space_dates(person, today):
    """(coming dates, dates of the last RECENT_DAYS days) for the personal page.

    A cancelled date is still listed among the coming ones, until its day."""
    gigs = team_space_gigs(person)
    coming = _gigs_of(person).filter(date__gte=today).order_by("date")
    recent = gigs.filter(date__lt=today, date__gte=today - timedelta(days=RECENT_DAYS))
    return list(coming), list(recent.order_by("-date"))


# --- personal account of a team member ----------------------------------------------------------


def pending_person_invitations(person):
    return PersonInvitation.objects.filter(
        person=person, accepted_at=None, revoked_at=None, expires_at__gt=timezone.now()
    )


def cancel_person_invitations(person):
    pending_person_invitations(person).update(revoked_at=timezone.now())


def create_person_invitation(person, user):
    """A new link to the card's address, valid for a week. The previous ones are cancelled."""
    with transaction.atomic():
        cancel_person_invitations(person)
        return PersonInvitation.objects.create(
            tenant=person.tenant,
            person=person,
            email=person.email.strip().lower(),
            token=secrets.token_urlsafe(32),
            created_by=user,
            expires_at=timezone.now() + timedelta(days=INVITATION_DAYS),
        )


def send_person_invitation(invitation, request):
    """E-mail the link. False if it could not leave (the owner then invites again)."""
    url = reverse("artist-invitation", args=[invitation.token])
    context = {
        "tenant": invitation.tenant,
        "url": request.build_absolute_uri(url),
        "days": INVITATION_DAYS,
    }
    mail = EmailMessage(
        subject="[Bòrd Pro] Votre espace personnel",
        body=render_to_string("tenants/artist_invitation_email.txt", context),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[invitation.email],
    )
    try:
        mail.send()
    except OSError as error:  # SMTP errors included; never log the address (CLAUDE.md §6.3)
        logger.error("An artist invitation could not be sent (%s).", type(error).__name__)
        return False
    return True


def person_invitation_is_blocked(invitation):
    """The card already has an account, or this address already has a card in the structure."""
    return (
        invitation.person.user_id is not None
        or Person.objects.filter(
            tenant=invitation.tenant, user__email__iexact=invitation.email
        ).exists()
    )


def accept_person_invitation(invitation, user):
    """Link `user` (saved or not yet) to the card, once."""
    with transaction.atomic():
        locked = PersonInvitation.objects.select_for_update().get(pk=invitation.pk)
        person = Person.objects.select_for_update().get(pk=locked.person_id)
        locked.person = person
        if not locked.is_usable or person_invitation_is_blocked(locked):
            raise CannotJoin
        user.save()
        person.user = user
        person.save(update_fields=["user"])
        locked.accepted_at = timezone.now()
        locked.save(update_fields=["accepted_at"])


def delete_orphan_accounts(user_ids):
    """Accounts left with no structure and no card are deleted (GDPR); staff accounts stay."""
    User.objects.filter(
        pk__in=user_ids, memberships__isnull=True, artist_cards__isnull=True, is_staff=False
    ).delete()


def unlink_person_account(person):
    """Take the personal account away from the card. The secret link is not touched."""
    with transaction.atomic():
        cancel_person_invitations(person)
        user_id, person.user = person.user_id, None
        person.save(update_fields=["user"])
        delete_orphan_accounts([user_id])


class CannotLeave(Exception):
    """The user is the last owner of the tenant: they must delete it or hand it over."""


def request_deletion(tenant):
    """Start the grace period. Asking twice keeps the first date.

    False if Stripe could not be told to stop the renewal.
    """
    if tenant.deletion_requested_at is None:
        tenant.deletion_requested_at = timezone.now()
        tenant.save(update_fields=["deletion_requested_at"])
    return _call_stripe(stop_renewal, tenant)


def cancel_deletion(tenant):
    """False if Stripe could not be told to renew again."""
    tenant.deletion_requested_at = None
    tenant.save(update_fields=["deletion_requested_at"])
    return _call_stripe(resume_renewal, tenant)


def deletion_date(tenant):
    """The day the data will be purged, or None if no deletion is pending."""
    if tenant.deletion_requested_at is None:
        return None
    return (tenant.deletion_requested_at + timedelta(days=DELETION_GRACE_DAYS)).date()


def leave_tenant(user, tenant):
    """Remove `user` from the tenant, unless they are its last owner."""
    membership = Membership.objects.get(user=user, tenant=tenant)
    if membership.role == Membership.Role.OWNER:
        other_owners = (
            Membership.objects.filter(tenant=tenant, role=Membership.Role.OWNER)
            .exclude(pk=membership.pk)
            .exists()
        )
        if not other_owners:
            raise CannotLeave
    membership.delete()


def _deletion_order(tenant):
    """Querysets to delete one after the other: what protects something goes first."""
    credit_notes = Invoice.objects.filter(tenant=tenant, kind=Invoice.Kind.CREDIT_NOTE)
    return [
        Payment.objects.filter(tenant=tenant),
        credit_notes,
        Invoice.objects.filter(tenant=tenant),
        Quote.objects.filter(tenant=tenant),
        Expense.objects.filter(tenant=tenant),
        Contract.objects.filter(tenant=tenant),
        Gig.objects.filter(tenant=tenant),  # roadmaps and crew go with their gig
        Contact.objects.filter(tenant=tenant),
        Promoter.objects.filter(tenant=tenant),
        Venue.objects.filter(tenant=tenant),
        Show.objects.filter(tenant=tenant),
    ]


def purge_tenant(tenant):
    """Delete the tenant, all its data and its stored files, for good.

    Django refuses to delete a tenant in one go because of the PROTECT links (an invoice
    protects its gig, a payment its invoice...). So the data goes in dependency order, on
    querysets: the model-level `delete()` guards on issued invoices are not involved.
    Files are removed only once the database change is committed. Users who belonged to no
    other tenant are deleted too (staff accounts are kept).

    The subscription is cancelled first: if Stripe fails, nothing is deleted.
    """
    cancel_subscription(tenant)
    files = [(field.storage, field.name) for _path, field in stored_files(tenant)]
    # The copies of the logo kept by the issued quotes and invoices.
    snapshots = [*Quote.objects.filter(tenant=tenant), *Invoice.objects.filter(tenant=tenant)]
    files += [
        (default_storage, doc.issuer_snapshot["logo"])
        for doc in snapshots
        if doc.issuer_snapshot.get("logo")
    ]
    with transaction.atomic():
        user_ids = list(tenant.memberships.values_list("user_id", flat=True))
        user_ids += Person.objects.filter(tenant=tenant, user__isnull=False).values_list(
            "user_id", flat=True
        )
        # A signed contract and its frozen version protect each other: break the loop first.
        Contract.objects.filter(tenant=tenant).update(signed_version=None)
        for queryset in _deletion_order(tenant):
            queryset.delete()
        tenant.delete()
        delete_orphan_accounts(user_ids)
    for storage, name in files:
        storage.delete(name)


def purge_due_tenants():
    """Purge the tenants whose grace period is over. Returns how many were deleted."""
    limit = timezone.now() - timedelta(days=DELETION_GRACE_DAYS)
    due = list(Tenant.objects.filter(deletion_requested_at__lte=limit))
    purged = 0
    for tenant in due:
        try:
            purge_tenant(tenant)
        except stripe.StripeError as error:  # tried again the next day
            logger.error("A purge was postponed (%s).", type(error).__name__)
        else:
            purged += 1
    return purged


# --- team (F-06) ---------------------------------------------------------------------

ROLE_SUGGESTIONS = [
    "Chanteur",
    "Chanteuse",
    "Guitariste",
    "Bassiste",
    "Batteur",
    "Pianiste",
    "Claviériste",
    "Technicien son",
    "Technicien lumière",
    "Régisseur",
    "Chargé de production",
]
STATUS_SUGGESTIONS = ["Intermittent", "Salarié", "Auto-entrepreneur", "Bénévole", "Amateur"]


def team_suggestions(tenant, field, fixed):
    """The proposed values followed by those this tenant already typed, without case duplicates."""
    typed = (
        Person.objects.filter(tenant=tenant).exclude(**{field: ""}).values_list(field, flat=True)
    )
    merged = {}
    for value in [*fixed, *typed]:
        merged.setdefault(value.casefold(), value)
    return sorted(merged.values(), key=str.casefold)
