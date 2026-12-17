import datetime
import re

import pytest
from django.core import mail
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
