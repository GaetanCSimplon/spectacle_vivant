"""The model of a show ("Mon modèle"): owner only, and the "date type" computed from it."""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts.models import Membership
from apps.finance.services import show_paratge
from apps.tenants import data_export
from apps.tenants.factories import MembershipFactory

from ..factories import ShowFactory
from ..forms import MODEL_FIELDS

pytestmark = pytest.mark.django_db

# The reference case of spec 03 §4.3 (funding only asked for), without its 10 % commission.
MODEL = {
    "artists_count": 4,
    "artist_fee": Decimal("250"),
    "technical_cost": Decimal("300"),
    "travel_cost": Decimal("450"),
    "other_cost": Decimal("100"),
    "creation_cost": Decimal("6000"),
    "planned_dates": 12,
    "default_price": Decimal("2500"),
}


def _post_data(**extra):
    return {"title": "Spectacle", "duration_minutes": 60, "default_price": "2500", **extra}


def _login(client, role=Membership.Role.OWNER):
    membership = MembershipFactory(role=role)
    client.force_login(membership.user)
    return membership.tenant


def test_the_owner_saves_the_model_and_reads_the_typical_date(client):
    tenant = _login(client)
    show = ShowFactory(tenant=tenant)
    data = _post_data(**{name: str(MODEL[name]) for name in MODEL_FIELDS if name in MODEL})

    response = client.post(
        reverse("catalog:show-update", args=[show.pk]), {**data, "artists_count": "4"}
    )

    assert response.status_code == 302
    show.refresh_from_db()
    assert show.artist_fee == Decimal("250")
    assert show.admin_cost is None
    page = client.get(show.get_absolute_url())
    result = page.context["typical"]
    # 2500 × 0,95 − (1450 + 850) − 500
    assert result.balance == Decimal("-425.00")
    assert result.floor_price == Decimal("2947.37")
    assert "Prix plancher (estimation)" in page.content.decode()


def test_a_negative_amount_is_refused(client):
    tenant = _login(client)
    show = ShowFactory(tenant=tenant)

    response = client.post(
        reverse("catalog:show-update", args=[show.pk]), _post_data(artist_fee="-1")
    )

    assert "artist_fee" in response.context["form"].errors


def test_a_member_neither_sees_nor_changes_the_model(client):
    tenant = _login(client, Membership.Role.MEMBER)
    show = ShowFactory(tenant=tenant, **MODEL)
    url = reverse("catalog:show-update", args=[show.pk])

    assert not set(MODEL_FIELDS) & set(client.get(url).context["form"].fields)
    assert client.post(url, _post_data(artist_fee="1", creation_cost="")).status_code == 302

    show.refresh_from_db()
    assert (show.artist_fee, show.creation_cost) == (Decimal("250"), Decimal("6000"))
    page = client.get(show.get_absolute_url())
    assert "typical" not in page.context
    assert "Mon modèle" not in page.content.decode()


def test_the_model_columns_are_in_the_owner_export_only():
    show = ShowFactory(**MODEL)

    header, rows = data_export.shows_rows(show.tenant)
    private_header, private_rows = data_export.shows_rows(show.tenant, include_private=True)

    assert "Cachet brut par artiste" not in header
    column = private_header.index("Cachet brut par artiste")
    assert private_rows[0][column] == "250,00"
    assert len(private_rows[0]) == len(private_header) and len(rows[0]) == len(header)


def test_another_tenant_gets_a_404_on_a_show_with_a_model(client):
    _login(client)
    show = ShowFactory(**MODEL)

    assert client.get(show.get_absolute_url()).status_code == 404
    url = reverse("catalog:show-update", args=[show.pk])
    assert client.post(url, _post_data(artist_fee="1")).status_code == 404
    show.refresh_from_db()
    assert show.artist_fee == Decimal("250")


@pytest.mark.parametrize(
    ("changes", "missing"),
    [
        ({"artist_fee": None}, "cachet brut par artiste"),
        ({"artists_count": None}, "nombre d'artistes"),
        ({"artists_count": 0}, "nombre d'artistes"),
        ({"planned_dates": None}, "dates prévues sur la saison"),
        ({"planned_dates": 0}, "dates prévues sur la saison"),
    ],
)
def test_no_figure_while_data_is_missing(changes, missing):
    result, names = show_paratge(ShowFactory(**{**MODEL, **changes}))

    assert result is None
    assert names == [missing]


def test_a_free_fee_and_no_creation_are_enough():
    show = ShowFactory(artists_count=2, artist_fee=Decimal("0"), default_price=Decimal("100"))

    result, missing = show_paratge(show)

    assert missing == []
    assert result.balance == Decimal("95.00")
