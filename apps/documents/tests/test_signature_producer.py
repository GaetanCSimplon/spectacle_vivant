import datetime

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Membership
from apps.gigs.factories import GigFactory
from apps.gigs.models import Gig
from apps.tenants.factories import MembershipFactory
from apps.tenants.models import Tenant

from .. import signature
from ..models import SignatureEvent, SignatureRequest
from ..services import generate_contract_pdf

pytestmark = pytest.mark.django_db

FORM = {
    "signer_name": "Marie Dupont",
    "signer_email": "orga@example.org",
    "producer_name": "Léa Roux",
    "producer_capacity": "Présidente",
    "accept": "on",
}


@pytest.fixture(autouse=True)
def _media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def owner(client):
    membership = MembershipFactory()
    client.force_login(membership.user)
    gig = GigFactory(tenant=membership.tenant, status=Gig.Status.CONFIRMED)
    return membership, gig, generate_contract_pdf(gig)


def _url(name, gig):
    return reverse(f"documents:{name}", args=[gig.pk])


def _send(client, gig):
    return client.post(_url("signature-send", gig), FORM)


def test_send_signs_for_the_producer_and_e_mails_the_link(client, owner):
    _, gig, contract = owner
    response = _send(client, gig)
    assert response.status_code == 302
    assert contract.pending_signature.signer_email == "orga@example.org"
    assert contract.signature_requests.get(role="producer").signed_name == "Léa Roux"
    assert len(mail.outbox) == 1 and "/signer/" in mail.outbox[0].body


def test_modal_and_missing_checkbox(client, owner):
    _, gig, contract = owner
    assert client.get(_url("signature-send", gig), HTTP_HX_REQUEST="true").status_code == 200
    response = client.post(_url("signature-send", gig), {**FORM, "accept": ""})
    assert response.status_code == 200 and contract.pending_signature is None


def test_send_needs_a_confirmed_date(client, owner):
    _, gig, contract = owner
    Gig.objects.filter(pk=gig.pk).update(status=Gig.Status.OPTION)
    _send(client, gig)
    assert contract.pending_signature is None and not mail.outbox


def test_reminder_gives_a_new_link_and_is_limited_to_once_a_day(client, owner):
    _, gig, contract = owner
    _send(client, gig)
    old = contract.pending_signature.token_hash
    client.post(_url("signature-remind", gig))
    assert contract.pending_signature.token_hash != old
    assert len(mail.outbox) == 2
    client.post(_url("signature-remind", gig))
    assert len(mail.outbox) == 2
    SignatureEvent.objects.filter(kind="reminder_sent").update(
        at=timezone.now() - datetime.timedelta(hours=25)
    )
    client.post(_url("signature-remind", gig))
    assert len(mail.outbox) == 3


def test_cancel_allows_a_new_version(client, owner):
    _, gig, contract = owner
    _send(client, gig)
    assert client.get(_url("signature-cancel", gig)).status_code == 200
    client.post(_url("signature-cancel", gig))
    assert contract.pending_signature is None
    generate_contract_pdf(gig)  # no longer refused


def test_contract_page_shows_status_and_button(client, owner):
    _, gig, _ = owner
    assert "Envoyer pour signature" in client.get(_url("contract-history", gig)).content.decode()
    _send(client, gig)
    page = client.get(_url("contract-history", gig)).content.decode()
    assert "En attente de la signature de Marie Dupont" in page and "Relancer" in page


def test_certificate_404_before_signature(client, owner):
    _, gig, _ = owner
    assert client.get(_url("signature-certificate", gig)).status_code == 404


def test_certificate_download_after_signature(client, owner):
    _, gig, contract = owner
    promoter, _token = signature.send_for_signature(
        contract, "o@example.org", "M D", "L R", "P", owner[0].user, "1.1.1.1", "UA"
    )
    SignatureRequest.objects.filter(pk=promoter.pk).update(
        certificate_file="certificat.pdf", status="signed"
    )
    # a stored file is needed to open it: write one at the stored path
    from django.conf import settings

    (settings.MEDIA_ROOT).mkdir(exist_ok=True)
    (settings.MEDIA_ROOT / "certificat.pdf").write_bytes(b"%PDF-1.4 cert")
    response = client.get(_url("signature-certificate", gig))
    assert response.status_code == 200 and response["Content-Type"] == "application/pdf"


@pytest.mark.parametrize(
    "name,method",
    [
        ("signature-send", "get"),
        ("signature-send", "post"),
        ("signature-remind", "post"),
        ("signature-cancel", "post"),
        ("signature-certificate", "get"),
    ],
)
def test_other_tenant_gets_404(client, owner, name, method):
    _, gig, _ = owner
    client.force_login(MembershipFactory().user)
    assert getattr(client, method)(_url(name, gig)).status_code == 404


@pytest.mark.parametrize("name", ["signature-send", "signature-remind", "signature-cancel"])
def test_manager_gets_403(client, owner, name):
    membership, gig, _ = owner
    manager = MembershipFactory(tenant=membership.tenant, role=Membership.Role.MEMBER)
    client.force_login(manager.user)
    assert client.post(_url(name, gig), FORM).status_code == 403
    assert client.get(_url("signature-send", gig)).status_code == 403


@pytest.mark.parametrize("plan", [Tenant.Plan.DECOUVERTE, Tenant.Plan.PILOTAGE])
def test_lower_plans_have_no_button_and_cannot_post(client, owner, plan):
    membership, gig, contract = owner
    Tenant.objects.filter(pk=membership.tenant.pk).update(plan=plan)
    assert (
        "Envoyer pour signature" not in client.get(_url("contract-history", gig)).content.decode()
    )
    assert _send(client, gig).status_code == 403
    assert contract.pending_signature is None


def test_login_is_required(client, owner):
    _, gig, _ = owner
    client.logout()
    assert _send(client, gig).status_code == 302


def test_contract_page_while_a_signature_is_pending(client, owner):
    _, gig, _ = owner
    before = client.get(_url("contract-history", gig)).content.decode()
    assert "Envoyer à l'organisateur" in before and "Compléter le contrat" in before
    assert "Annulez la demande de signature" not in before
    _send(client, gig)
    page = client.get(_url("contract-history", gig)).content.decode()
    assert "Annulez la demande de signature pour générer une nouvelle version" in page
    assert "Envoyer à l'organisateur" not in page and "Compléter le contrat" not in page
    assert 'btn btn-secondary" disabled' in page
    assert page.count("btn-primary") == 1  # only "Relancer"
