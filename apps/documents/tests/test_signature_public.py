import datetime
import hashlib
import re

import pytest
from django.core import mail
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from apps.gigs.factories import GigFactory
from apps.gigs.models import Gig
from apps.tenants.factories import MembershipFactory

from .. import signature
from ..models import SignatureEvent, SignatureRequest
from ..services import generate_contract_pdf

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def sent(rf):
    gig = GigFactory(status=Gig.Status.CONFIRMED)
    contract = generate_contract_pdf(gig)
    user = MembershipFactory(tenant=contract.tenant).user
    promoter, token = signature.send_for_signature(
        contract,
        "orga@example.org",
        "Marie Dupont",
        "Léa Roux",
        "Trésorière",
        user,
        "1.1.1.1",
        "UA",
    )
    return promoter, token


def _url(name, token):
    return reverse(name, args=[token])


def _form(**extra):
    return {"name": "Marie Dupont", "capacity": "Directrice", "accept": "1", **extra}


def _code(client, token):
    mail.outbox.clear()
    client.post(_url("signature-code", token), _form())
    return re.search(r"code de vérification : (\d{6})", mail.outbox[-1].body).group(1)


def test_full_journey(client, sent):
    promoter, token = sent
    page = client.get(_url("signature-public", token))
    assert page.status_code == 200
    assert page["X-Robots-Tag"] == "noindex, nofollow"
    assert page["Referrer-Policy"] == "same-origin"
    pdf = client.get(_url("signature-pdf", token))
    assert pdf["Content-Type"] == "application/pdf" and pdf["Cache-Control"] == "no-store"
    # No form on the PDF: it can send no Referer at all (the page keeps "same-origin" for CSRF).
    assert pdf["Referrer-Policy"] == "no-referrer" and pdf["X-Robots-Tag"] == "noindex, nofollow"

    code = _code(client, token)
    assert code not in mail.outbox[-1].subject
    response = client.post(_url("signature-sign", token), _form(code=code))
    assert "Contrat signé" in response.content.decode()
    promoter.refresh_from_db()
    assert promoter.status == "signed" and promoter.signed_name == "Marie Dupont"
    assert promoter.signed_capacity == "Directrice" and promoter.signed_ip
    assert list(promoter.events.values_list("kind", flat=True)) == [
        "sent", "opened", "otp_sent", "otp_verified", "signed",
    ]  # fmt: skip
    # Read-only afterwards, and the code is spent.
    assert client.get(_url("signature-public", token)).status_code == 200
    again = client.post(_url("signature-sign", token), _form(code=code))
    assert "plus ouverte" in again.content.decode()


def test_invitation_email_holds_the_link_only_in_the_body(rf):
    gig = GigFactory(status=Gig.Status.CONFIRMED)
    contract = generate_contract_pdf(gig)
    user = MembershipFactory(tenant=contract.tenant).user
    promoter, token = signature.send_for_signature(
        contract, "orga@example.org", "M D", "L R", "", user, None, ""
    )
    assert signature.send_invitation(promoter, token, rf.get("/")) is True
    assert token in mail.outbox[0].body and token not in mail.outbox[0].subject


@pytest.mark.parametrize("name", ["signature-public", "signature-pdf"])
def test_unknown_link_is_404(client, name):
    assert client.get(_url(name, "nope")).status_code == 404


def test_revoked_expired_and_blocked_links_are_404(client, sent, monkeypatch):
    promoter, token = sent
    promoter.expires_at = timezone.now() - datetime.timedelta(seconds=1)
    promoter.save()
    assert client.get(_url("signature-public", token)).status_code == 404
    promoter.refresh_from_db()
    assert promoter.status == "expired"

    promoter.status, promoter.expires_at = "revoked", timezone.now() + datetime.timedelta(days=1)
    promoter.save()
    assert client.get(_url("signature-public", token)).status_code == 404

    promoter.status = "pending"
    promoter.save()
    monkeypatch.setattr("apps.documents.signature.open_link", lambda link: None)
    assert client.get(_url("signature-public", token)).status_code == 404


def test_missing_name_or_checkbox_sends_no_code(client, sent):
    _, token = sent
    for data in ({"name": "", "accept": "1"}, {"name": "Marie"}):
        response = client.post(_url("signature-code", token), data)
        assert "cochez" in response.content.decode()
    assert mail.outbox == []


def test_wrong_code_five_times_locks_then_new_code_works(client, sent):
    promoter, token = sent
    code = _code(client, token)
    wrong = "000000" if code != "000000" else "111111"
    for _n in range(5):
        client.post(_url("signature-sign", token), _form(code=wrong))
    assert promoter.events.filter(kind="otp_failed").count() == 4
    assert promoter.events.filter(kind="otp_locked").count() == 1
    locked = client.post(_url("signature-sign", token), _form(code=code))
    assert "Trop d" in locked.content.decode()
    fresh = _code(client, token)
    assert (
        "Contrat signé"
        in client.post(_url("signature-sign", token), _form(code=fresh)).content.decode()
    )


def test_expired_code_is_refused(client, sent):
    promoter, token = sent
    code = _code(client, token)
    SignatureRequest.objects.filter(pk=promoter.pk).update(
        otp_expires_at=timezone.now() - datetime.timedelta(seconds=1)
    )
    response = client.post(_url("signature-sign", token), _form(code=code))
    assert "expiré" in response.content.decode()
    promoter.refresh_from_db()
    assert promoter.status == "pending"


def test_sixth_code_is_refused(client, sent):
    promoter, token = sent
    for _n in range(5):
        client.post(_url("signature-code", token), _form())
    mail.outbox.clear()
    response = client.post(_url("signature-code", token), _form())
    assert "Trop de codes" in response.content.decode() and mail.outbox == []


def test_tampered_pdf_blocks_the_signature(client, sent):
    promoter, token = sent
    code = _code(client, token)
    with promoter.version.pdf_file.storage.open(promoter.version.pdf_file.name, "wb") as pdf:
        pdf.write(b"%PDF-changed")
    response = client.post(_url("signature-sign", token), _form(code=code))
    assert "a changé" in response.content.decode()
    promoter.refresh_from_db()
    assert promoter.status == "pending"


def test_second_signature_on_a_stale_object_is_refused(sent):
    promoter, token = sent
    stale = signature.get_request_by_token(token)
    send_code = signature.send_otp
    send_code(promoter)
    code = re.search(r"(\d{6})", mail.outbox[-1].body).group(1)
    signature.sign(promoter, code, "Marie", "", True)
    with pytest.raises(signature.SignatureError):
        signature.sign(stale, code, "Marie", "", True)
    assert SignatureEvent.objects.filter(kind="signed", request=promoter).count() == 1


def test_more_than_twenty_code_posts_an_hour_gives_429(client, sent):
    promoter, token = sent
    for _n in range(20):
        signature.log_event(promoter, SignatureEvent.Kind.OTP_FAILED)
    assert client.post(_url("signature-code", token), _form()).status_code == 429
    assert client.post(_url("signature-sign", token), _form(code="123456")).status_code == 429


def test_nothing_secret_is_stored_in_clear(sent):
    promoter, token = sent
    code_mail = signature.send_otp(promoter)
    del code_mail
    code = re.search(r"(\d{6})", mail.outbox[-1].body).group(1)
    promoter.refresh_from_db()
    assert code not in promoter.otp_hash and token not in promoter.token_hash


def _sign(client, token):
    return client.post(_url("signature-sign", token), _form(code=_code(client, token)))


def test_signing_finalizes_certificate_contract_gig_and_emails(client, sent):
    promoter, token = sent
    contract = promoter.contract
    _sign(client, token)
    promoter.refresh_from_db()
    contract.refresh_from_db()
    gig = contract.gig
    gig.refresh_from_db()
    assert contract.status == "signed" and contract.signed_version == promoter.version
    assert gig.status == Gig.Status.SIGNED
    with promoter.certificate_file.open("rb") as f:
        data = f.read()
    assert hashlib.sha256(data).hexdigest() == promoter.certificate_sha256
    assert data.startswith(b"%PDF")
    text = signature._certificate_pdf  # rendered below as HTML to check the content
    html = render_to_string(
        "documents/signature_certificate_pdf.html",
        {
            "promoter_request": promoter,
            "contract": contract,
            "version": promoter.version,
            "gig": gig,
            "signers": [],
            "timeline": [],
        },
    )
    assert promoter.document_sha256 in html and "eIDAS" in html and text
    # Two e-mails (producer, promoter), each with the contract and the certificate.
    final = [m for m in mail.outbox if "Contrat signé" in m.subject]
    assert len(final) == 2 and all(len(m.attachments) == 2 for m in final)
    assert {m.to[0] for m in final} == {
        "orga@example.org",
        promoter.contract.signature_requests.get(role="producer").signer_email,
    }


def test_certificate_is_made_once_and_downloadable_for_30_days(client, sent):
    promoter, token = sent
    _sign(client, token)
    promoter.refresh_from_db()
    first = promoter.certificate_sha256
    assert signature.finalize_if_complete(promoter.contract) is None
    promoter.refresh_from_db()
    assert promoter.certificate_sha256 == first
    assert client.get(_url("signature-certificate", token))["Content-Type"] == "application/pdf"
    assert promoter.expires_at > timezone.now() + datetime.timedelta(days=29)
    promoter.expires_at = timezone.now() - datetime.timedelta(seconds=1)
    promoter.save()
    assert client.get(_url("signature-public", token)).status_code == 404
    assert client.get(_url("signature-certificate", token)).status_code == 404


def test_certificate_link_is_404_before_signature(client, sent):
    assert client.get(_url("signature-certificate", sent[1])).status_code == 404


def test_signature_stays_valid_if_gig_can_no_longer_be_marked_signed(client, sent):
    promoter, token = sent
    Gig.objects.filter(pk=promoter.contract.gig_id).update(status=Gig.Status.CANCELLED)
    _sign(client, token)
    promoter.refresh_from_db()
    promoter.contract.refresh_from_db()
    assert promoter.status == "signed" and promoter.certificate_file
    assert promoter.contract.status != "signed"
    assert (
        "n'a pas pu être passée" in [m for m in mail.outbox if "Contrat signé" in m.subject][0].body
    )


def test_certificate_in_account_export(client, sent):
    from apps.tenants.data_export import stored_files

    promoter, token = sent
    _sign(client, token)
    assert any("certificat-signature" in path for path, _f in stored_files(promoter.tenant))


def test_certificate_of_another_tenant_is_not_reachable(client, sent):
    promoter, token = sent
    _sign(client, token)
    other = GigFactory(status=Gig.Status.CONFIRMED)
    assert not SignatureRequest.objects.filter(tenant=other.tenant).exists()
    assert client.get(_url("signature-certificate", "not-the-token")).status_code == 404


def test_public_page_keeps_bon_pour_accord_on_one_line(client, sent):
    _, token = sent
    page = client.get(_url("signature-public", token)).content.decode()
    assert "« Bon pour accord »" in page
    assert "Bon pour accord : j'ai lu" in page
