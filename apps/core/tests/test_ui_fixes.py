"""UI redesign, PR 3: Radar margin, "Social du mois", one title per date, amounts to the cent."""

import re
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.gigs.factories import GigFactory
from apps.tenants.factories import MembershipFactory

pytestmark = pytest.mark.django_db

RADAR_SPACE = "pb-24 lg:pr-20"


def _login(client):
    membership = MembershipFactory()
    client.force_login(membership.user)
    return membership.tenant


def _html(client, name, *args):
    return client.get(reverse(name, args=args)).content.decode()


def test_the_radar_button_has_its_own_space_only_where_it_is_shown(client):
    assert RADAR_SPACE not in _html(client, "account_login")

    _login(client)

    assert RADAR_SPACE in _html(client, "home")


@pytest.mark.parametrize("name", ["tenants:social", "tenants:social-history"])
def test_social_du_mois_has_its_title_its_menu_entry_and_no_bord_tabs(client, name):
    _login(client)

    content = _html(client, name)

    assert "Social du mois</h1>" in content
    assert "Parties de Bòrd" not in content
    assert re.search(r'aria-current="page"\s*>(?:(?!</a>).)*Social du mois</a>', content, re.S)


def test_a_date_has_one_title_in_the_tab_the_heading_and_the_breadcrumb(client):
    gig = GigFactory(
        tenant=_login(client),
        venue__name="Le Bikini",
        venue__city="Ramonville",
        show__title="Aube",
    )

    content = _html(client, "gigs:detail", gig.pk)

    title = "Le Bikini, Ramonville, Aube"
    assert f"<title>{title} — " in content
    assert f"<h1>{title}</h1>" in content
    assert gig.promoter.name in content
    assert content.count(title) >= 3


def test_the_date_page_shows_its_amounts_to_the_cent_in_mono(client):
    gig = GigFactory(tenant=_login(client), price=Decimal("1800.50"))

    content = _html(client, "gigs:detail", gig.pk)

    assert '<span class="data">1\xa0800,50 €</span> HT' in content
    assert '<span class="data whitespace-nowrap">0,00 €</span>' in content
