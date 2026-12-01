"""After logout, the Back button must not show a private page again (GEN-01)."""

import pytest
from django.urls import reverse

from apps.tenants.factories import MembershipFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def logged_in(client):
    client.force_login(MembershipFactory().user)
    return client


def test_a_private_page_is_never_stored(logged_in):
    response = logged_in.get(reverse("gigs:list"))
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    # htmx keeps no copy of the page in localStorage either.
    assert '"historyCacheSize": 0, "refreshOnHistoryMiss": true' in response.content.decode()


@pytest.mark.parametrize("url_name", ["legal-notice", "legal-terms"])
def test_an_anonymous_page_is_unchanged(client, url_name):
    response = client.get(reverse(url_name))
    assert response.status_code == 200
    assert "no-store" not in response.get("Cache-Control", "")


def test_a_view_keeps_its_own_cache_control(logged_in):
    # never_cache views send more than "no-store": the middleware must not overwrite it.
    response = logged_in.get(reverse("admin:index"))
    assert "max-age=0" in response["Cache-Control"]


def test_after_logout_a_private_page_asks_to_log_in(logged_in):
    logged_in.post(reverse("account_logout"))
    response = logged_in.get(reverse("gigs:list"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("account_login"))
