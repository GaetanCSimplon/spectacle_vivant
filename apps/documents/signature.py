"""Built-in electronic signature (F-46). PR 1: sending, looking a request up, expiry, revoking."""

import datetime
import hashlib
import hmac
import logging
import secrets

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.tenants.billing import open_link

from . import services
from .models import Contract, SignatureEvent, SignatureRequest

logger = logging.getLogger(__name__)

SIGNATURE_DAYS = 30
OTP_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_MAX_SENDS = 5
MAX_CODE_POSTS_PER_HOUR = 20


class SignatureError(Exception):
    """The signature request cannot be sent or cancelled right now."""


def hash_token(raw_token):
    return hashlib.sha256(raw_token.encode()).hexdigest()


def log_event(sig_request, kind, ip=None, user_agent="", **details):
    return SignatureEvent.objects.create(
        tenant=sig_request.tenant,
        request=sig_request,
        kind=kind,
        ip=ip,
        user_agent=user_agent,
        details=details,
    )


def refresh_expiry(sig_request):
    """Expiry is worked out when the request is looked at: no scheduled task."""
    if sig_request.status == SignatureRequest.Status.PENDING and (
        sig_request.expires_at <= timezone.now()
    ):
        sig_request.status = SignatureRequest.Status.EXPIRED
        sig_request.save(update_fields=["status"])
        log_event(sig_request, SignatureEvent.Kind.EXPIRED)
    return sig_request


def send_for_signature(
    contract, signer_email, signer_name, producer_name, producer_capacity, producer_user, ip, ua
):
    """Freeze the latest version, sign it for the producer and open the promoter's request.

    Returns `(promoter_request, raw_token)`. The raw token exists only here: the caller puts
    it in the e-mail (PR 2). Nothing is stored but its hash.
    """
    with transaction.atomic():
        contract = Contract.objects.select_for_update().get(pk=contract.pk, tenant=contract.tenant)
        for stale in contract.signature_requests.filter(status=SignatureRequest.Status.PENDING):
            refresh_expiry(stale)
        if contract.status == Contract.Status.SIGNED:
            raise SignatureError(_("Ce contrat est déjà signé."))
        if contract.pending_signature:
            raise SignatureError(_("Une demande de signature est déjà en cours."))
        version = contract.latest_version
        if version is None:
            raise SignatureError(_("Générez d'abord le contrat avant de l'envoyer à signer."))
        if not version.annexes_snapshot:
            raise SignatureError(services.NO_ANNEXES)
        if not (signer_email and signer_name and producer_name):
            raise SignatureError(_("Le nom et l'adresse e-mail du signataire sont nécessaires."))
        with version.pdf_file.open("rb") as pdf:
            sha256 = hashlib.sha256(pdf.read()).hexdigest()

        now = timezone.now()
        common = {
            "tenant": contract.tenant,
            "contract": contract,
            "version": version,
            "document_sha256": sha256,
            "expires_at": now + datetime.timedelta(days=SIGNATURE_DAYS),
        }
        producer = SignatureRequest.objects.create(
            **common,
            role=SignatureRequest.Role.PRODUCER,
            status=SignatureRequest.Status.SIGNED,
            # No link for the producer (signed while logged in): a throw-away hash keeps it unique.
            token_hash=hash_token(secrets.token_urlsafe(32)),
            signer_email=producer_user.email,
            signer_name_expected=producer_name,
            signed_name=producer_name,
            signed_capacity=producer_capacity,
            signed_at=now,
            signed_ip=ip,
            signed_user_agent=ua,
        )
        raw_token = secrets.token_urlsafe(32)
        promoter = SignatureRequest.objects.create(
            **common,
            role=SignatureRequest.Role.PROMOTER,
            token_hash=hash_token(raw_token),
            signer_email=signer_email,
            signer_name_expected=signer_name,
        )
        services.mark_contract_sent(contract.gig)
        log_event(producer, SignatureEvent.Kind.SIGNED, ip, ua)
        log_event(promoter, SignatureEvent.Kind.SENT, ip, ua, sent_to=signer_email)
    return promoter, raw_token


def get_request_by_token(raw_token):
    """The open promoter request behind a link, or None (unknown, cancelled, expired, blocked)."""
    sig_request = (
        SignatureRequest.objects.select_related("tenant", "contract", "version")
        .filter(token_hash=hash_token(raw_token), role=SignatureRequest.Role.PROMOTER)
        .first()
    )
    sig_request = open_link(sig_request)
    if sig_request is None:
        return None
    refresh_expiry(sig_request)
    if sig_request.status not in (SignatureRequest.Status.PENDING, SignatureRequest.Status.SIGNED):
        return None
    return sig_request


def revoke(contract, user):
    """Cancel the request in progress: a new version becomes possible again."""
    with transaction.atomic():
        contract = Contract.objects.select_for_update().get(pk=contract.pk, tenant=contract.tenant)
        if contract.status == Contract.Status.SIGNED:
            raise SignatureError(_("Ce contrat est déjà signé."))
        requests = list(contract.signature_requests.filter(status=SignatureRequest.Status.PENDING))
        if not requests:
            raise SignatureError(_("Aucune demande de signature en cours."))
        # The producer's own signature belonged to this attempt: it is cancelled with it.
        requests += list(
            contract.signature_requests.filter(
                status=SignatureRequest.Status.SIGNED, version_id=requests[0].version_id
            )
        )
        for sig_request in requests:
            sig_request.status = SignatureRequest.Status.REVOKED
            sig_request.save(update_fields=["status"])
            log_event(sig_request, SignatureEvent.Kind.REVOKED, by=user.pk)


def _mail(to, subject, template, context):
    """Send one text e-mail. False if it could not leave (never log the address: §6.3)."""
    mail = EmailMessage(
        subject=subject,
        body=render_to_string(template, context),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[to],
    )
    try:
        mail.send()
    except OSError:
        logger.warning("Signature e-mail could not be sent")
        return False
    return True


def send_invitation(sig_request, raw_token, request):
    """E-mail the signing link to the promoter. False if it could not leave."""
    gig = sig_request.contract.gig
    context = {
        "tenant": sig_request.tenant,
        "gig": gig,
        "url": request.build_absolute_uri(reverse("signature-public", args=[raw_token])),
        "expires_at": sig_request.expires_at,
    }
    return _mail(
        sig_request.signer_email,
        f"[Bòrd Pro] Contrat à signer : {gig.show.title}",
        "documents/signature/invitation_email.txt",
        context,
    )


def _otp_hash(sig_request, code):
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, f"{sig_request.pk}:{code}".encode(), hashlib.sha256).hexdigest()


def too_many_code_posts(sig_request):
    since = timezone.now() - datetime.timedelta(hours=1)
    kinds = (SignatureEvent.Kind.OTP_SENT, SignatureEvent.Kind.OTP_FAILED)
    return sig_request.events.filter(at__gte=since, kind__in=kinds).count() >= (
        MAX_CODE_POSTS_PER_HOUR
    )


def send_otp(sig_request, ip=None, user_agent=""):
    """Send a fresh 6-digit code to the signer's address (valid 10 minutes, 5 sends at most)."""
    with transaction.atomic():
        locked = SignatureRequest.objects.select_for_update().get(pk=sig_request.pk)
        if locked.status != SignatureRequest.Status.PENDING:
            raise SignatureError(_("Cette demande n'est plus ouverte."))
        if locked.otp_sent_count >= OTP_MAX_SENDS:
            raise SignatureError(
                _("Trop de codes ont été demandés. Contactez l'expéditeur du contrat.")
            )
        code = f"{secrets.randbelow(10**6):06d}"
        locked.otp_hash = _otp_hash(locked, code)
        locked.otp_expires_at = timezone.now() + datetime.timedelta(minutes=OTP_MINUTES)
        locked.otp_attempts = 0
        locked.otp_sent_count += 1
        locked.save(update_fields=["otp_hash", "otp_expires_at", "otp_attempts", "otp_sent_count"])
        log_event(locked, SignatureEvent.Kind.OTP_SENT, ip, user_agent, count=locked.otp_sent_count)
    sent = _mail(
        locked.signer_email,
        "[Bòrd Pro] Votre code de vérification",
        "documents/signature/code_email.txt",
        {"code": code, "minutes": OTP_MINUTES},
    )
    if not sent:
        raise SignatureError(_("Le code n'a pas pu être envoyé. Réessayez dans un instant."))


def sign(sig_request, raw_code, typed_name, capacity, accepted, ip=None, user_agent=""):
    """Record the promoter's signature if the code is right and the PDF is still the one sent."""
    typed_name, capacity = typed_name.strip(), capacity.strip()
    if not typed_name or not accepted:
        raise SignatureError(_("Saisissez votre nom et cochez « Bon pour accord »."))
    error = None
    with transaction.atomic():
        locked = SignatureRequest.objects.select_for_update().get(pk=sig_request.pk)
        refresh_expiry(locked)
        now = timezone.now()
        if locked.status != SignatureRequest.Status.PENDING:
            error = _("Cette demande n'est plus ouverte.")
        elif locked.otp_attempts >= OTP_MAX_ATTEMPTS:
            error = _("Trop d'essais. Demandez un nouveau code.")
        elif not locked.otp_hash or locked.otp_expires_at is None or locked.otp_expires_at <= now:
            error = _("Ce code a expiré. Demandez un nouveau code.")
        elif not hmac.compare_digest(locked.otp_hash, _otp_hash(locked, raw_code.strip())):
            locked.otp_attempts += 1
            locked.save(update_fields=["otp_attempts"])
            kind = (
                SignatureEvent.Kind.OTP_LOCKED
                if locked.otp_attempts >= OTP_MAX_ATTEMPTS
                else SignatureEvent.Kind.OTP_FAILED
            )
            log_event(locked, kind, ip, user_agent, attempts=locked.otp_attempts)
            error = _("Ce code n'est pas le bon.")
        else:
            with locked.version.pdf_file.open("rb") as pdf:
                unchanged = hashlib.sha256(pdf.read()).hexdigest() == locked.document_sha256
            if not unchanged:
                logger.error("Signature blocked: contract PDF changed since it was sent")
                error = _("Ce document a changé depuis son envoi. Contactez l'expéditeur.")
            else:
                locked.status = SignatureRequest.Status.SIGNED
                locked.signed_name, locked.signed_capacity = typed_name, capacity
                locked.signed_at, locked.signed_ip = now, ip
                locked.signed_user_agent = user_agent
                locked.otp_hash, locked.otp_expires_at = "", None
                locked.save()
                log_event(locked, SignatureEvent.Kind.OTP_VERIFIED, ip, user_agent)
                log_event(locked, SignatureEvent.Kind.SIGNED, ip, user_agent)
                # PR 3: finalize_if_complete(contract) (certificate, "signed" status, e-mails).
    if error:
        raise SignatureError(error)
    return locked
