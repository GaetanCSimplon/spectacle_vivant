"""Built-in electronic signature (F-46). PR 1: sending, looking a request up, expiry, revoking."""

import datetime
import hashlib
import secrets

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.tenants.billing import open_link

from . import services
from .models import Contract, SignatureEvent, SignatureRequest

SIGNATURE_DAYS = 30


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
