"""The presentation site on www, the application on app, from one Django."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.tenants.factories import MembershipFactory

pytestmark = pytest.mark.django_db

WWW, APP, APEX, OTHER = "www.bordpro.fr", "app.bordpro.fr", "bordpro.fr", "x.scalingo.io"


@pytest.fixture(autouse=True)
def split(settings):
    settings.VITRINE_HOST = WWW
    settings.SITE_DOMAIN = APP
    settings.ALLOWED_HOSTS = [WWW, APP, APEX, OTHER]


def get(client, host, path):
    return client.get(path, HTTP_HOST=host, secure=True)


@pytest.mark.parametrize(("vitrine", "app"), [("", APP), (WWW, ""), (APP, APP)])
def test_nothing_changes_while_the_addresses_are_not_split(client, settings, vitrine, app):
    settings.VITRINE_HOST, settings.SITE_DOMAIN = vitrine, app

    for host in (WWW, APP):
        assert get(client, host, "/").status_code == 200
        assert get(client, host, "/tarifs/").status_code == 200
        assert get(client, host, "/accounts/login/").status_code == 200
    assert 'rel="canonical"' not in get(client, APP, "/aide/").content.decode()


def test_the_bare_domain_redirects_to_www(client):
    response = get(client, APEX, "/tarifs/?a=1")

    assert response.status_code == 301
    assert response["Location"] == f"https://{WWW}/tarifs/?a=1"


def test_no_loop_when_the_application_is_on_the_bare_domain(client, settings):
    settings.SITE_DOMAIN = APEX

    assert get(client, APEX, "/accounts/login/").status_code == 200
    assert get(client, APEX, "/")["Location"] == reverse("account_login")


@pytest.mark.parametrize(
    "path", ["/", "/fonctionnalites/", "/tarifs/", "/faq/", "/contact/", "/sitemap.xml"]
)
def test_www_serves_the_site(client, path):
    assert get(client, WWW, path).status_code == 200


@pytest.mark.parametrize(
    "path",
    [
        "/accounts/login/?next=/dates/",
        "/dates/",
        "/admin/",
        "/feuille-de-route/abc/",
        "/signer/abc/",
        "/stripe/webhook/",
    ],
)
def test_www_sends_the_application_to_app(client, path):
    response = get(client, WWW, path)

    assert response.status_code == 302
    assert response["Location"] == f"https://{APP}{path}"


@pytest.mark.parametrize(
    "path", ["/fonctionnalites/", "/tarifs/", "/faq/", "/contact/", "/sitemap.xml"]
)
def test_app_sends_the_site_to_www(client, path):
    response = get(client, APP, path)

    assert response.status_code == 302
    assert response["Location"] == f"https://{WWW}{path}"


def test_app_sends_a_visitor_to_the_login_page(client):
    response = get(client, APP, "/")

    assert response["Location"] == reverse("account_login")
    content = get(client, APP, response["Location"]).content.decode()
    assert f'href="https://{WWW}/"' in content


def test_app_keeps_the_dashboard_of_a_logged_in_user(client):
    client.force_login(MembershipFactory(tenant__name="Compagnie du Soleil").user)

    response = get(client, APP, "/")

    assert "Compagnie du Soleil" in response.content.decode()
    assert 'rel="canonical"' not in response.content.decode()


@pytest.mark.parametrize("host", [WWW, APP])
@pytest.mark.parametrize("path", ["/aide/", "/infos/mentions-legales/"])
def test_help_and_legal_pages_are_on_both_and_name_www(client, host, path):
    if path.startswith("/infos/"):
        path = reverse("legal-notice")

    response = get(client, host, path)

    assert response.status_code == 200
    assert f'<link rel="canonical" href="https://{WWW}{path}">' in response.content.decode()


def test_the_secret_links_and_the_webhook_stay_on_app(client):
    assert get(client, APP, "/feuille-de-route/unknown/").status_code == 404
    response = client.post("/stripe/webhook/", HTTP_HOST=APP, secure=True)
    assert response.status_code not in (301, 302)


def test_the_scalingo_address_still_serves_everything(client):
    assert get(client, OTHER, "/tarifs/").status_code == 200
    assert get(client, OTHER, "/accounts/login/").status_code == 200


def test_the_contact_form_is_accepted_on_www_with_the_csrf_check(mailoutbox):
    client = Client(enforce_csrf_checks=True)
    token = get(client, WWW, "/contact/").context["csrf_token"]

    response = client.post(
        "/contact/",
        {
            "name": "A",
            "email": "a@example.com",
            "message": "Bonjour, une invitation ?",
            "csrfmiddlewaretoken": token,
        },
        HTTP_HOST=WWW,
        HTTP_ORIGIN=f"https://{WWW}",
        secure=True,
    )

    assert response.status_code == 302 and len(mailoutbox) == 1


def test_the_site_names_www_for_search_engines(client, settings):
    settings.SITE_INDEXABLE = True

    page = get(client, WWW, "/tarifs/").content.decode()
    sitemap = get(client, WWW, "/sitemap.xml").content.decode()
    www_robots = get(client, WWW, "/robots.txt").content.decode()
    app_robots = get(client, APP, "/robots.txt").content.decode()

    assert f'<link rel="canonical" href="https://{WWW}/tarifs/">' in page
    assert f'content="https://{WWW}/static/site/img/' in page
    assert f"<loc>https://{WWW}/tarifs/</loc>" in sitemap
    assert f"Sitemap: https://{WWW}/sitemap.xml" in www_robots
    assert app_robots.splitlines() == ["User-agent: *", "Disallow: /"]
