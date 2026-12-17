import datetime
import hashlib

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.gigs import services as gig_services
from apps.gigs.factories import GigFactory
from apps.gigs.models import Gig
from apps.tenants.factories import MembershipFactory

from .. import signature
from ..factories import SignatureRequestFactory, make_contract_ready
from ..models import Contract, SignatureEvent, SignatureRequest
from ..services import ContractSigningError, generate_contract_pdf, mark_contract_signed

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def _contract():
    gig = GigFactory(status=Gig.Status.CONFIRMED)
    return generate_contract_pdf(gig)


def _send(contract, user=None):
    user = user or MembershipFactory(tenant=contract.tenant).user
    return signature.send_for_signature(
        contract,
        "orga@example.org",
        "Marie Dupont",
        "Léa Roux",
        "Trésorière",
        user,
        "1.2.3.4",
        "UA",
    )


def test_send_creates_both_requests_and_events():
    contract = _contract()
    promoter, token = _send(contract)

    producer = contract.signature_requests.get(role="producer")
    assert producer.status == "signed" and producer.signed_name == "Léa Roux"
    assert promoter.status == "pending" and promoter.signer_email == "orga@example.org"
    assert contract.pending_signature == promoter
    contract.refresh_from_db()
    assert contract.sent_at is not None
    assert list(SignatureEvent.objects.values_list("kind", flat=True)) == ["signed", "sent"]
    assert promoter.expires_at > timezone.now() + datetime.timedelta(days=29)


def test_the_raw_token_is_not_stored_anywhere():
    contract = _contract()
    promoter, token = _send(contract)

    assert promoter.token_hash == hashlib.sha256(token.encode()).hexdigest()
    for request in SignatureRequest.objects.all():
        for field in request._meta.concrete_fields:
            assert token not in str(getattr(request, field.attname))
    assert signature.get_request_by_token(token) == promoter


def test_the_hash_is_the_one_of_the_sent_version():
    contract = _contract()
    promoter, _token = _send(contract)

    with contract.latest_version.pdf_file.open("rb") as pdf:
        assert promoter.document_sha256 == hashlib.sha256(pdf.read()).hexdigest()
    assert promoter.version == contract.latest_version


def test_a_second_pending_request_is_refused():
    contract = _contract()
    _send(contract)

    with pytest.raises(signature.SignatureError):
        _send(contract)


def test_the_database_allows_one_pending_request_per_contract_and_role():
    contract = _contract()
    SignatureRequestFactory(contract=contract)

    with pytest.raises(IntegrityError), transaction.atomic():
        SignatureRequestFactory(contract=contract)


def test_empty_names_and_missing_version_are_refused():
    with pytest.raises(signature.SignatureError):
        signature.send_for_signature(
            _contract(), "a@b.fr", "", "Léa", "Présidente", MembershipFactory().user, None, ""
        )
    empty = GigFactory(status=Gig.Status.CONFIRMED)
    from ..factories import ContractFactory

    with pytest.raises(signature.SignatureError):
        _send(ContractFactory(gig=empty, tenant=empty.tenant))


def test_a_pending_request_blocks_new_versions_and_manual_signing():
    contract = _contract()
    _send(contract)

    with pytest.raises(ContractSigningError):
        generate_contract_pdf(contract.gig)
    with pytest.raises(ContractSigningError):
        mark_contract_signed(contract.gig)
    assert contract.versions.count() == 1


def test_revoking_allows_a_new_version_again():
    contract = _contract()
    _send(contract)

    signature.revoke(contract, MembershipFactory(tenant=contract.tenant).user)

    assert contract.pending_signature is None
    assert set(contract.signature_requests.values_list("status", flat=True)) == {"revoked"}
    generate_contract_pdf(contract.gig)
    assert contract.versions.count() == 2
    with pytest.raises(signature.SignatureError):
        signature.revoke(contract, MembershipFactory().user)


def test_expiry_is_worked_out_when_looked_at(monkeypatch):
    contract = _contract()
    promoter, token = _send(contract)
    later = timezone.now() + datetime.timedelta(days=31)
    monkeypatch.setattr(timezone, "now", lambda: later)

    assert contract.pending_signature is None  # an overdue request no longer blocks
    assert signature.get_request_by_token(token) is None
    promoter.refresh_from_db()
    assert promoter.status == "expired"
    assert promoter.events.filter(kind="expired").count() == 1
    # and a new one can be sent
    _send(contract)


def test_unknown_token_and_blocked_structure_answer_none(monkeypatch):
    contract = _contract()
    _promoter, token = _send(contract)

    assert signature.get_request_by_token("nope") is None
    monkeypatch.setattr("apps.tenants.billing.is_blocked", lambda tenant: True)
    assert signature.get_request_by_token(token) is None


def test_events_cannot_be_updated_or_deleted():
    contract = _contract()
    promoter, _token = _send(contract)
    event = promoter.events.first()

    event.details = {"x": 1}
    with pytest.raises(Exception):  # noqa: B017
        event.save()
    with pytest.raises(Exception):  # noqa: B017
        event.delete()


def test_a_gig_with_a_pending_request_can_still_be_deleted():
    contract = _contract()
    _send(contract)

    gig_services.delete_blank_gig(contract.gig)

    assert not SignatureRequest.objects.exists()


def test_purging_a_structure_removes_its_signatures():
    from apps.tenants.services import purge_tenant

    contract = _contract()
    _send(contract)

    purge_tenant(contract.tenant)

    assert not SignatureRequest.objects.exists() and not SignatureEvent.objects.exists()


def test_the_generate_view_shows_the_error_while_pending(client):
    contract = _contract()
    _send(contract)
    membership = MembershipFactory(tenant=contract.tenant)
    client.force_login(membership.user)

    response = client.post(reverse("documents:contract-generate", args=[contract.gig.pk]))

    assert response.status_code == 302
    assert contract.versions.count() == 1


def test_complete_the_contract_is_read_only_while_pending(client):
    contract = _contract()
    _send(contract)
    client.force_login(MembershipFactory(tenant=contract.tenant).user)

    response = client.get(reverse("documents:contract-complete", args=[contract.gig.pk]))

    assert response.status_code == 302


def test_make_contract_ready_still_works():
    gig = GigFactory(status=Gig.Status.CONFIRMED)
    make_contract_ready(gig)
    assert Contract.objects.filter(gig=gig).exists()
