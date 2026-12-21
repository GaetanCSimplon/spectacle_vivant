"""The public presentation site: what a visitor sees before logging in."""

from pathlib import Path

import pytest
from django.urls import reverse

from apps.tenants.billing import PRICES
from apps.tenants.factories import MembershipFactory
from apps.tenants.plans import FEATURE_LABELS, PLANS, Plan

pytestmark = pytest.mark.django_db

SLOGAN = "Prenez le contrôle de votre tournée."
PAGES = ["home", "site-features", "site-pricing", "site-faq", "site-contact"]


@pytest.mark.parametrize("name", PAGES)
def test_every_page_opens_without_an_account(client, name):
    response = client.get(reverse(name))

    assert response.status_code == 200
    assert 'name="viewport"' in response.content.decode()


def test_the_home_page_carries_the_slogan_and_the_charter_messages(client):
    content = client.get(reverse("home")).content.decode()

    assert SLOGAN in content
    assert "Contacts, dates, contrats, budgets et équipe : tout au même endroit." in content
    assert "Prenez votre tournée en main" not in content  # the mockup's slogan, not the charter's
    assert "Pour les artistes autoproduits" in content


def test_the_main_action_is_to_get_in_touch_while_sign_up_is_by_invitation(client, settings):
    settings.SIGNUP_REQUIRES_INVITATION = True

    content = client.get(reverse("home")).content.decode()

    assert reverse("site-contact") in content
    assert "Demander une invitation" in content
    assert reverse("account_signup") not in content


def test_the_main_action_is_to_sign_up_when_sign_up_is_open(client, settings):
    settings.SIGNUP_REQUIRES_INVITATION = False

    content = client.get(reverse("home")).content.decode()

    assert reverse("account_signup") in content
    assert "Commencer gratuitement" in content
    assert "Demander une invitation" not in content
    assert "Choisir Pilotage" in content and "Choisir Collectif" in content


def test_the_header_offers_the_sign_in_to_a_visitor(client):
    content = client.get(reverse("site-features")).content.decode()

    assert reverse("account_login") in content


def test_a_logged_in_user_gets_a_link_to_the_app_instead(client):
    client.force_login(MembershipFactory().user)

    content = client.get(reverse("site-features")).content.decode()

    assert "Mon espace" in content
    assert reverse("account_login") not in content


def test_a_logged_in_user_still_gets_the_dashboard_on_the_home_page(client):
    membership = MembershipFactory(tenant__name="Compagnie du Soleil")
    client.force_login(membership.user)

    response = client.get(reverse("home"))

    assert "Compagnie du Soleil" in response.content.decode()
    assert "site/home.html" not in [t.name for t in response.templates]


def test_the_contact_page_shows_the_address_from_the_settings(client, settings):
    settings.CONTACT_EMAIL = "bonjour@example.org"

    content = client.get(reverse("site-contact")).content.decode()

    assert 'href="mailto:bonjour@example.org"' in content


def test_the_legal_pages_are_linked_from_every_page(client):
    for name in PAGES:
        content = client.get(reverse(name)).content.decode()
        for legal in ("legal-notice", "legal-terms", "legal-privacy"):
            assert reverse(legal) in content


def test_the_legal_reminder_is_in_the_footer(client):
    content = client.get(reverse("home")).content.decode()

    assert "il ne remplace pas les obligations légales" in content


# --- search engines -------------------------------------------------------


@pytest.mark.parametrize("name", PAGES)
def test_pages_are_hidden_from_search_engines_until_the_site_is_ready(client, name):
    content = client.get(reverse(name)).content.decode()

    assert '<meta name="robots" content="noindex, nofollow">' in content


@pytest.mark.parametrize("name", PAGES)
def test_pages_can_be_indexed_when_the_setting_says_so(client, settings, name):
    settings.SITE_INDEXABLE = True

    content = client.get(reverse(name)).content.decode()

    assert "noindex" not in content


def test_robots_txt_blocks_everything_by_default(client):
    response = client.get(reverse("robots"))

    assert response["Content-Type"].startswith("text/plain")
    assert response.content.decode().splitlines() == ["User-agent: *", "Disallow: /"]


def test_robots_txt_opens_only_the_presentation_pages_when_indexable(client, settings):
    settings.SITE_INDEXABLE = True

    body = client.get(reverse("robots")).content.decode()

    assert "Allow: /$" in body and "Allow: /fonctionnalites/" in body
    assert "Allow: /aide/" in body and "Allow: /faq/" in body
    assert "Allow: /tarifs/" in body
    assert "Disallow: /" in body
    assert "Sitemap: http://testserver/sitemap.xml" in body


def test_the_sitemap_lists_only_the_presentation_and_help_pages(client):
    body = client.get(reverse("sitemap")).content.decode()

    assert body.count("<loc>") == 5 + 11  # presentation pages + help sheets
    assert "/aide/" in body
    assert "/fonctionnalites/" in body and "/contact/" in body
    assert "/dates/" not in body and "/accounts/" not in body


# --- the home page: structure and honesty ----------------------------------------------------

import html  # noqa: E402
import re  # noqa: E402


@pytest.mark.parametrize("name", PAGES)
def test_the_name_is_spelled_as_the_charter_says_and_the_official_logo_is_used(client, name):
    content = client.get(reverse(name)).content.decode()

    assert "BÒRD PRO" not in content and "Bord Pro" not in content
    assert "brand/logo-white.svg" in content  # on navy: the white logo (charter 5)


def test_the_home_has_one_h1_that_is_the_slogan(client):
    content = client.get(reverse("home")).content.decode()

    assert len(re.findall(r"<h1[ >]", content)) == 1
    assert re.search(r"<h1[^>]*>\s*" + re.escape(SLOGAN), content)


def test_the_home_marks_as_coming_only_what_is_not_built(client):
    content = client.get(reverse("home")).content.decode()
    badge = '<span class="chip soon">À venir</span>'

    assert f"carte schématique {badge}" in content
    assert f"Bilan de fin de tournée {badge}" in content
    assert content.count(badge) == 2  # Radar and Paratge exist


def test_the_home_promises_nothing_the_app_does_not_do(client):
    content = client.get(reverse("home")).content.decode()

    for claim in ("contre-proposition", "brouillon", "application mobile", "projets", "iOS"):
        assert claim.lower() not in content.lower(), claim


def test_the_home_asks_nothing_from_third_parties_and_links_to_the_prices(client):
    content = client.get(reverse("home")).content.decode()

    assert "fonts.googleapis" not in content and "fonts.gstatic" not in content
    assert reverse("site-pricing") in content
    css = (Path(__file__).resolve().parents[3] / "static" / "site" / "site.css").read_text()
    assert "https://" not in css


def test_the_home_has_a_skip_link_and_the_viewport_for_a_phone(client):
    content = client.get(reverse("home")).content.decode()

    assert 'href="#contenu"' in content and 'id="contenu"' in content
    assert 'name="viewport"' in content


# --- the features page --------------------------------------------------------------------------


def test_the_features_page_has_one_h1_and_every_linked_section(client):
    content = client.get(reverse("site-features")).content.decode()

    assert len(re.findall(r"<h1[ >]", content)) == 1
    anchors = re.findall(r'href="(?:/fonctionnalites/)?#([\w-]+)"', content)
    assert {"diffusion", "perimetre", "radar", "mobile"} <= set(anchors)
    for anchor in anchors:
        assert f'id="{anchor}"' in content, anchor


def test_the_features_page_marks_as_coming_only_what_is_not_built(client):
    content = client.get(reverse("site-features")).content.decode()
    badge = ' <span class="chip soon">À venir</span></dt>'

    assert f"Vue de tournée multi-dates et itinéraire{badge}" in content
    assert f"Bilan de fin de tournée{badge}" in content
    assert content.count("À venir") == 2


def test_the_features_page_promises_nothing_the_app_does_not_do(client):
    content = client.get(reverse("site-features")).content.decode().lower()

    for claim in (
        "google agenda",
        "synchronisation",
        "application mobile",
        "brouillon",
        "contre-proposition",
        "projets",
        "qui relancer",
        "fonts.googleapis",
    ):
        assert claim not in content, claim
    assert "il ne calcule pas les bulletins" in content
    assert "avec ou sans tva" in content


def test_the_features_page_asks_for_an_invitation(client, settings):
    settings.SIGNUP_REQUIRES_INVITATION = True

    content = client.get(reverse("site-features")).content.decode()

    assert "Demander une invitation" in content
    assert reverse("account_signup") not in content


def test_the_contact_page_is_the_invitation_request(client):
    content = client.get(reverse("site-contact")).content.decode()

    assert len(re.findall(r"<h1[ >]", content)) == 1
    assert "Demandez votre invitation" in content and "sur invitation" in content
    assert content.count('type="submit"') == 1 and "Envoyer ma demande" in content
    assert 'aria-labelledby="form-title"' in content and 'id="form-title"' in content
    assert "n'est pas enregistré" in html.unescape(content)
    assert "page-hero" in content  # same header block as the other pages


def test_contact_page_has_no_landmark_inside_main(client):
    html = client.get(reverse("site-contact")).content.decode()
    assert "<aside" not in html


# --- the FAQ ------------------------------------------------------------------------------------


def test_the_faq_publishes_no_draft_note_and_every_linked_section(client):
    content = client.get(reverse("site-faq")).content.decode()

    assert len(re.findall(r"<h1[ >]", content)) == 1
    for draft in ("À valider", "À trancher", "Jeff", "507"):
        assert draft not in content, draft
    for anchor in re.findall(r'href="#([\w-]+)"', content):
        assert f'id="{anchor}"' in content or anchor.startswith("i-"), anchor


def test_the_faq_prices_and_limits_are_those_of_the_app(client):
    content = html.unescape(client.get(reverse("site-faq")).content.decode()).replace("\xa0", " ")

    for monthly, yearly in PRICES.values():
        assert f"{monthly} € par mois, ou {yearly} € par an" in content
    free = PLANS[Plan.DECOUVERTE]["limits"]
    assert (
        f"{free['accesses']} accès, jusqu’à {free['gigs']} dates actives, "
        f"{free['contacts']} contacts et {free['shows']} spectacle"
    ) in content
    assert f"Collectif : {PLANS[Plan.COLLECTIF]['limits']['accesses']} accès" in content


# --- the pricing page ---------------------------------------------------------------------------

# Row of the comparison table -> feature of apps/tenants/plans.py that opens it.
ROWS = {
    "Export de l’agenda (.ics)": "agenda",
    "Clauses libres du contrat": "contract_clauses",
    "Signature électronique": "e_signature",
    "Prévu / réel et écarts": "budget_detail",
    "Exports comptables": "accounting_exports",
    "Gestion sociale simplifiée": "social",
    "Export pour préparer la paie": "social",
    "Feuilles de route": "roadmaps",
    "Documents de tournée": "tour_documents",
    "Radar, rappels inclus": "radar",
    "Paratge, l’agent": "paratge",
    "Bòrd Artiste, l’espace des artistes": "artist_space",
}


def table_rows(client):
    content = html.unescape(client.get(reverse("site-pricing")).content.decode())
    rows = {}
    for label, cells in re.findall(r'<tr><th scope="row">(.*?)</th>(.*?)</tr>', content):
        values = re.findall(r"<td>(.*?)</td>", cells)
        rows[re.sub(r" <span.*", "", label)] = [
            True if 'aria-label="Oui"' in v else False if 'aria-label="Non"' in v else v
            for v in values
        ]
    return rows


def test_the_comparison_table_gives_the_features_and_limits_of_the_app(client):
    rows = table_rows(client)
    plans = [PLANS[p] for p in (Plan.DECOUVERTE, Plan.PILOTAGE, Plan.COLLECTIF)]

    assert set(ROWS.values()) == set(FEATURE_LABELS)  # a new feature must get its row
    for label, feature in ROWS.items():
        assert rows[label] == [feature in p["features"] for p in plans], label
    for label, key in (
        ("Accès inclus, vous compris", "accesses"),
        ("Dates actives", "gigs"),
        ("Contacts professionnels", "contacts"),
        ("Fiches spectacle", "shows"),
    ):
        for cell, plan in zip(rows[label], plans, strict=True):
            limit = plan["limits"][key]
            assert cell.startswith("Illimité") if limit is None else cell == str(limit), label


def test_the_pricing_page_shows_the_prices_that_are_charged(client):
    content = html.unescape(client.get(reverse("site-pricing")).content.decode()).replace(
        "\xa0", " "
    )

    for monthly, yearly in PRICES.values():
        assert f'data-monthly="{monthly} €<small> / mois</small>"' in content
        assert f'data-yearly="{yearly} €<small> / an</small>"' in content
        assert f'data-eq-year="soit {yearly // 12} € par mois"' in content


@pytest.mark.parametrize("by_invitation", [True, False])
def test_the_pricing_page_buttons_follow_the_sign_up_setting(client, settings, by_invitation):
    settings.SIGNUP_REQUIRES_INVITATION = by_invitation

    content = client.get(reverse("site-pricing")).content.decode()

    assert ("Choisir Collectif" in content) is not by_invitation
    assert (reverse("account_signup") in content) is not by_invitation


def test_the_pricing_page_marks_as_coming_only_what_is_not_built(client):
    content = client.get(reverse("site-pricing")).content.decode()

    assert content.count("À venir") == 4  # multi-date view and final report: card and table
    for claim in ("google agenda", "application mobile", "contre-proposition", "brouillon"):
        assert claim not in content.lower(), claim
