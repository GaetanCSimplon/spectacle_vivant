"""Shared components of the redesign (2026-11-29): tabs, back button, width, buttons."""

from pathlib import Path

import pytest
from django.urls import reverse

from apps.tenants.factories import MembershipFactory

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "name", ["gigs:list", "gigs:calendar", "addressbook:directory", "document-library"]
)
def test_the_tabs_are_grouped_and_mark_the_current_one(client, name):
    client.force_login(MembershipFactory().user)

    content = client.get(reverse(name)).content.decode()
    tabs = content.split('<nav class="segmented"')[1].split("</nav>")[0]

    assert tabs.count('aria-current="true"') == 1
    assert "max-w-[80rem]" in content and "max-w-[90rem]" not in content


def test_a_block_button_is_full_width_below_the_computer_breakpoint_only():
    css = (ROOT / "css/source.css").read_text()

    assert "w-full lg:w-auto" in css.split("  .btn-block {")[1].split("}")[0]
    assert ".btn-light {" in css
