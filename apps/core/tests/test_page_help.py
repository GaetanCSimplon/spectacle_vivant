import re
from pathlib import Path

import pytest
from django.template.loader import render_to_string

from apps.core import help as help_pages

TEMPLATES = Path(__file__).resolve().parents[3] / "templates"
SCREENS = [
    "gigs/wizard/wizard_base.html",
    "documents/contract_complete.html",
    "documents/billing.html",
    "tenants/settings.html",
    "tenants/social.html",
    "catalog/_model_card.html",
]
INCLUDE = re.compile(r'_page_help\.html" with uid="(\w+)" .*? sheet="([\w-]+)" anchor="([\w-]+)"')


def _bubbles(template):
    return INCLUDE.findall((TEMPLATES / template).read_text(encoding="utf-8"))


@pytest.mark.parametrize("template", SCREENS)
def test_each_screen_has_one_bubble_to_an_existing_section(template):
    bubbles = _bubbles(template)

    assert len(bubbles) == 1
    _, sheet, anchor = bubbles[0]
    assert f'id="{anchor}"' in help_pages.render_sheet(sheet)[1]  # a renamed title fails here


def test_the_bubble_links_to_the_section_and_is_accessible():
    html = render_to_string(
        "components/_page_help.html",
        {"uid": "x", "text": "Texte", "sheet": "les-dates", "anchor": "comment-je-cree-une-date"},
    )

    assert 'href="/aide/les-dates/#comment-je-cree-une-date"' in html
    assert 'aria-controls="page-help-x"' in html and ":aria-expanded" in html
    assert "@keydown.escape" in html


def test_bubble_ids_are_unique():
    uids = [_bubbles(t)[0][0] for t in SCREENS]
    assert len(set(uids)) == len(uids)
