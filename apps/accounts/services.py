import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from .models import AccessInvitation, Membership, User

logger = logging.getLogger(__name__)

INVITATION_DAYS = 7


class CannotJoin(Exception):
    """The link is no longer usable, or the address already belongs to a structure."""


def is_tenant_owner(user, tenant):
    return Membership.objects.filter(user=user, tenant=tenant, role=Membership.Role.OWNER).exists()


def has_structure(email):
    return Membership.objects.filter(user__email__iexact=email).exists()


def pending_invitations(tenant):
    return AccessInvitation.objects.filter(
        tenant=tenant, accepted_at=None, revoked_at=None, expires_at__gt=timezone.now()
    )


def create_access_invitation(tenant, user, email):
    """A new link valid for a week. The previous ones of this address are cancelled."""
    email = email.strip().lower()
    now = timezone.now()
    with transaction.atomic():
        pending_invitations(tenant).filter(email=email).update(revoked_at=now)
        return AccessInvitation.objects.create(
            tenant=tenant,
            email=email,
            token=secrets.token_urlsafe(32),
            created_by=user,
            expires_at=now + timedelta(days=INVITATION_DAYS),
        )


def send_access_invitation(invitation, request):
    """E-mail the link. False if it could not leave (the owner then invites again)."""
    context = {
        "tenant": invitation.tenant,
        "url": request.build_absolute_uri(reverse("access-invitation", args=[invitation.token])),
        "days": INVITATION_DAYS,
    }
    mail = EmailMessage(
        subject="[Bòrd Pro] Votre invitation",
        body=render_to_string("accounts/invitation_email.txt", context),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[invitation.email],
    )
    try:
        mail.send()
    except OSError as error:  # SMTP errors included; never log the address (CLAUDE.md §6.3)
        logger.error("An access invitation could not be sent (%s).", type(error).__name__)
        return False
    return True


def accept_invitation(invitation, user):
    """Make `user` (saved or not yet) a manager of the inviting structure, once."""
    with transaction.atomic():
        locked = AccessInvitation.objects.select_for_update().get(pk=invitation.pk)
        if not locked.is_usable or has_structure(locked.email):
            raise CannotJoin
        user.access_removed = False
        user.save()
        Membership.objects.create(user=user, tenant=locked.tenant, role=Membership.Role.MEMBER)
        locked.accepted_at = timezone.now()
        locked.save(update_fields=["accepted_at"])


def account_for(email):
    return User.objects.filter(email__iexact=email).first()


def remove_manager(membership):
    """The account stays, without access to the structure. Never used on an owner."""
    with transaction.atomic():
        membership.user.access_removed = True
        membership.user.save(update_fields=["access_removed"])
        membership.delete()
