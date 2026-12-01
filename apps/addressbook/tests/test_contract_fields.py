import pytest
from django.urls import reverse

from apps.tenants.factories import MembershipFactory

from ..factories import PromoterFactory

pytestmark = pytest.mark.django_db


def _edit(client, promoter, **fields):
    data = {"name": promoter.name, **fields}
    return client.post(reverse("addressbook:promoter-update", args=[promoter.pk]), data)


def _promoter(client):
    membership = MembershipFactory()
    client.force_login(membership.user)
    return PromoterFactory(tenant=membership.tenant)


def test_the_contract_fields_are_saved(client):
    promoter = _promoter(client)

    response = _edit(
        client,
        promoter,
        legal_form="Association",
        licence_categories="2, 3",
        licence_exempt="on",
        licence_exemption_reason="Moins de 7 représentations",
        admin_contact_name="Léa Roy",
        admin_contact_email="lea@asso.fr",
        admin_contact_phone="0102030405",
    )

    assert response.status_code == 302
    promoter.refresh_from_db()
    assert promoter.legal_form == "Association"
    assert promoter.licence_categories == "2, 3"
    assert promoter.licence_exempt
    assert promoter.admin_contact_name == "Léa Roy"
    assert promoter.admin_contact_email == "lea@asso.fr"


def test_an_invalid_admin_email_is_refused(client):
    promoter = _promoter(client)

    response = _edit(client, promoter, admin_contact_email="pas un e-mail")

    assert response.status_code == 200
    promoter.refresh_from_db()
    assert promoter.admin_contact_email == ""


def test_another_signatory_is_saved_and_shown_on_the_card(client):
    promoter = _promoter(client)

    _edit(
        client,
        promoter,
        representative_name="Paul Durand",
        representative_role="Maire",
        signatory_name="Nora Blanc",
        signatory_role="Adjointe à la culture",
    )

    promoter.refresh_from_db()
    assert promoter.signatory_name == "Nora Blanc"
    page = client.get(reverse("addressbook:promoter-detail", args=[promoter.pk]))
    assert "Nora Blanc, Adjointe à la culture" in page.content.decode()
