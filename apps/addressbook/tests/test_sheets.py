"""Lists and sheets of the address book after the UI redesign (PR 12)."""

import pytest
from django.urls import reverse

from apps.addressbook.factories import PromoterFactory, VenueFactory
from apps.gigs.factories import GigFactory
from apps.tenants.factories import MembershipFactory, TenantFactory

from .helpers import directory_url, list_get

pytestmark = pytest.mark.django_db


@pytest.fixture
def tenant(client):
    membership = MembershipFactory()
    client.force_login(membership.user)
    return membership.tenant


def test_the_list_shows_city_phone_and_the_number_of_lines(client, tenant):
    PromoterFactory(tenant=tenant, city="Sète", phone="0467102030")
    PromoterFactory(tenant=TenantFactory(), city="Ville étrangère")

    page = client.get(directory_url("promoter")).content.decode()

    assert "Sète" in page and "0467102030" in page
    assert '<span class="data text-sm text-stone-500">1</span>' in page
    assert "Ville étrangère" not in page


@pytest.mark.parametrize("kind", ["promoter", "venue", "contact"])
def test_the_live_search_updates_the_export_link_beside_the_title(client, tenant, kind):
    page = client.get(directory_url(kind)).content.decode()
    fragment = list_get(client, kind, {"q": "abc"}, HTTP_HX_REQUEST="true").content.decode()

    assert page.count('id="export-link"') == 1 and "hx-swap-oob" not in page
    link = fragment.split('id="export-link"')[1].split(">")[0]
    assert "q=abc" in link and 'hx-swap-oob="true"' in link


@pytest.mark.parametrize(
    ("route", "field", "heading"),
    [
        ("addressbook:promoter-detail", "promoter", "Spectacle et lieu"),
        ("addressbook:venue-detail", "venue", "Spectacle et organisateur"),
        ("catalog:show-detail", "show", "Lieu et organisateur"),
    ],
)
def test_each_sheet_lists_its_dates_in_a_table(client, tenant, route, field, heading):
    gig = GigFactory(tenant=tenant, status="cancelled")
    other = GigFactory(tenant=TenantFactory())

    page = client.get(reverse(route, args=[getattr(gig, field).pk])).content.decode()

    assert heading in page
    assert f'<tr id="gig-{gig.pk}">' in page and f'<tr id="gig-{other.pk}">' not in page
    assert reverse("gigs:detail", args=[gig.pk]) in page
    assert "Annulée" in page


def test_a_sheet_without_dates_or_contacts_says_so(client, tenant):
    venue = VenueFactory(tenant=tenant)

    page = client.get(reverse("addressbook:venue-detail", args=[venue.pk])).content.decode()

    assert "Aucune date pour" in page and "Aucun contact enregistré." in page
