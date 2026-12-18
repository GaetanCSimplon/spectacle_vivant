import re

import pytest
from django.urls import reverse

from apps.accounts.factories import UserFactory
from apps.core import help as help_pages
from apps.tenants.factories import TenantFactory

pytestmark = pytest.mark.django_db

PAGES = [reverse("help-index")] + [reverse("help-page", args=[s]) for s in help_pages.SLUGS[1:]]


@pytest.mark.parametrize("url", PAGES)
def test_every_sheet_is_public_with_a_single_title(client, url):
    response = client.get(url)

    assert response.status_code == 200
    assert response.content.decode().count("<h1") == 1


@pytest.mark.parametrize("path", ["inconnue", "..", "%2e%2e", "..%2fsettings", "sommaire.md", "11"])
def test_an_unlisted_sheet_is_a_404(client, path):
    assert client.get(f"/aide/{path}/").status_code == 404


def test_the_summary_slug_also_answers(client):
    # /aide/sommaire/ is a listed slug but the summary lives at /aide/
    assert client.get("/aide/sommaire/").status_code == 200  # same content, harmless


def test_raw_html_in_a_text_is_shown_not_run(monkeypatch):
    md = help_pages._markdown()
    html = md.render("# Titre\n\n<script>alert(1)</script>\n\n[x](javascript:alert(1))")

    assert "<script>" not in html
    assert 'href="javascript:' not in html


def test_titles_have_an_anchor():
    _, html = help_pages.render_sheet("devis-et-contrat")

    assert 'id="comment-je-fais-un-contrat-de-cession"' in html


def test_tables_are_wrapped_to_scroll_on_a_phone():
    _, html = help_pages.render_sheet("sommaire")

    assert '<div class="help-table" tabindex="0">' in html


@pytest.mark.parametrize("slug", help_pages.SLUGS)
def test_links_between_sheets_point_to_real_pages_and_anchors(client, slug):
    _, html = help_pages.render_sheet(slug)

    assert ".md" not in html  # every link to a sheet was rewritten
    for href in re.findall(r'href="(/aide/[^"#]*)(?:#([^"]*))?"', html):
        response = client.get(href[0])
        assert response.status_code == 200, href
        if href[1]:
            assert f'id="{href[1]}"' in response.content.decode(), href


def test_the_summary_links_to_the_other_sheets():
    _, html = help_pages.render_sheet("sommaire")

    assert reverse("help-page", args=["les-dates"]) in html
    assert "premier-test" not in html


def test_a_user_without_a_structure_is_not_sent_to_the_onboarding(client):
    client.force_login(UserFactory())

    assert client.get(reverse("help-index")).status_code == 200


def test_a_blocked_structure_reads_the_help(client, monkeypatch):
    from apps.core import middleware
    from apps.tenants.factories import MembershipFactory

    membership = MembershipFactory(tenant=TenantFactory())
    client.force_login(membership.user)
    monkeypatch.setattr(middleware, "is_blocked", lambda tenant: True)

    assert client.get(reverse("help-index")).status_code == 200


def test_the_help_link_is_in_the_footer_and_the_sidebar(client):
    from apps.tenants.factories import MembershipFactory

    anonymous = client.get(reverse("account_login")).content.decode()
    client.force_login(MembershipFactory().user)
    logged_in = client.get(reverse("home")).content.decode()

    assert reverse("help-index") in anonymous
    assert logged_in.count(reverse("help-index")) >= 2  # sidebar + footer
    assert reverse("help-index") in client.get(reverse("site-features")).content.decode()


def test_the_sitemap_lists_the_sheets(client):
    body = client.get(reverse("sitemap")).content.decode()

    for url in PAGES:
        assert url in body


def test_a_visitor_sees_the_login_link_not_the_return_link(client):
    html = client.get(reverse("help-page", args=["les-dates"])).content.decode()

    assert reverse("account_login") in html
    assert "Retour à l’application" not in html


def test_a_logged_in_user_sees_the_return_link(client):
    client.force_login(UserFactory())
    html = client.get(reverse("help-page", args=["les-dates"])).content.decode()

    assert "Retour à l’application" in html
    assert "Me connecter" not in html


def test_a_quote_starting_with_a_label_becomes_a_callout():
    _, html = help_pages.render_sheet("sommaire")

    assert 'class="help-callout help-callout-trap"' in html
    assert "<blockquote>" not in html  # every plain quote of the sheets is still a quote


def test_the_summary_feature_table_is_shown_as_tiles_and_the_others_scroll():
    _, summary = help_pages.render_sheet("sommaire")

    assert summary.count('<div class="help-cards">') == 1
    assert '<div class="help-table" tabindex="0">' in summary


def test_plan_names_in_brackets_become_pills():
    _, html = help_pages.render_sheet("devis-et-contrat")

    assert '<span class="help-pill">Collectif</span>' in html


def test_the_table_of_contents_lists_the_level_2_titles():
    assert (
        "comment-je-fais-un-contrat-de-cession",
        "Comment je fais un contrat de cession ?",
    ) in help_pages.toc("devis-et-contrat")


def test_the_page_marks_the_current_sheet_and_lists_all_of_them(client):
    html = client.get(reverse("help-page", args=["les-dates"])).content.decode()

    assert html.count('aria-current="page"') == 1
    assert html.count("<i>") == len(help_pages.SHEETS)
    assert 'href="#' in html  # the table of contents
