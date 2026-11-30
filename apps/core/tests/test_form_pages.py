"""Redesigned long forms and assistant: the error summary and the layout they rely on."""

import pytest
from django.urls import reverse

from apps.tenants.factories import MembershipFactory

pytestmark = pytest.mark.django_db

SUMMARY = "corrigez les informations signalées"


@pytest.fixture
def logged_in(client):
    membership = MembershipFactory()
    client.force_login(membership.user)
    return client


@pytest.mark.parametrize(
    ("url_name", "field_id"),
    [
        ("addressbook:promoter-create", "id_name"),
        ("addressbook:venue-create", "id_name"),
        ("addressbook:contact-create", "id_name"),
        ("catalog:show-create", "id_title"),
        ("tenants:person-create", "id_first_name"),
    ],
)
def test_a_refused_form_lists_its_errors_at_the_top(logged_in, url_name, field_id):
    url = reverse(url_name)
    assert 'role="alert"' not in logged_in.get(url).content.decode()

    page = logged_in.post(url, {}).content.decode()

    assert SUMMARY in page
    assert f'href="#{field_id}"' in page
    assert f'id="{field_id}"' in page


def test_the_assistant_marks_the_current_step_and_keeps_both_buttons_together(logged_in):
    page = logged_in.get(reverse("gigs:wizard-show")).content.decode()

    assert page.count('aria-current="step"') == 1
    assert 'class="segmented"' in page
    assert "Annuler" in page and "Créer et continuer" in page
