""" "Mes cachets / Mes heures" (account only) and the home-screen manifest."""

import datetime
import json
from decimal import Decimal
from pathlib import Path

import pytest
from django.conf import settings
from django.urls import reverse

from apps.accounts.factories import UserFactory
from apps.gigs.factories import GigFactory, GigMemberFactory
from apps.gigs.models import Gig

from .. import services, social
from ..factories import PersonFactory

pytestmark = pytest.mark.django_db

TODAY = datetime.date(2026, 6, 15)


def _artist(**fields):
    return PersonFactory(user=UserFactory(), **fields)


def _on(person, date=TODAY, status=Gig.Status.CONFIRMED, **member):
    gig = GigFactory(tenant=person.tenant, date=date, status=status)
    GigMemberFactory(gig=gig, tenant=person.tenant, person=person, **member)
    return gig


def test_an_artist_counts_cachets_times_twelve_done_and_coming():
    person = _artist(is_artist=True, is_technician=False)
    _on(person, TODAY - datetime.timedelta(days=1), cachet_count=2, cachet_amount=Decimal("300.50"))
    _on(person, TODAY, Gig.Status.SIGNED, cachet_count=1, cachet_amount=Decimal("150"))

    done, coming = social.own_year(person, TODAY)

    assert (done["cachets"], done["hours"], done["gross"]) == (2, 24, Decimal("300.50"))
    assert (coming["cachets"], coming["hours"], coming["gross"]) == (1, 12, Decimal("150"))


def test_a_technician_counts_real_hours_and_missing_values_are_not_zero():
    person = _artist(is_artist=False, is_technician=True)
    _on(person, hours=Decimal("7.5"))
    _on(person, TODAY + datetime.timedelta(days=1))

    done, coming = social.own_year(person, TODAY)

    assert done["lines"] == [] and done["gross"] is None
    assert (coming["hours"], coming["without_hours"]) == (Decimal("7.5"), 1)
    assert (coming["gross"], coming["without_gross"]) == (None, 2)


def test_options_cancelled_dates_other_years_and_colleagues_are_left_out():
    person = _artist(is_artist=True)
    money = {"cachet_count": 1, "cachet_amount": Decimal("999")}
    _on(person, status=Gig.Status.OPTION, **money)
    _on(person, status=Gig.Status.CANCELLED, **money)
    _on(person, datetime.date(2025, 12, 31), **money)
    _on(person, datetime.date(2027, 1, 1), **money)
    mine = _on(person, cachet_count=1, cachet_amount=Decimal("100"))
    colleague = PersonFactory(tenant=person.tenant)
    GigMemberFactory(gig=mine, tenant=person.tenant, person=colleague, **money)
    _on(PersonFactory(user=person.user), **money)  # my card in another structure

    done, coming = social.own_year(person, TODAY)

    assert done["lines"] == [] and [line.row.gig for line in coming["lines"]] == [mine]
    assert coming["gross"] == Decimal("100")


def test_the_page_shows_my_amounts_and_says_what_is_missing(client):
    person = _artist(is_artist=True, is_technician=False)
    today = datetime.date.today()
    _on(person, today, cachet_count=1, cachet_amount=Decimal("123.45"))
    _on(person, today)
    client.force_login(person.user)

    page = client.get(reverse("my-fees", args=[person.pk]))

    html = page.content.decode()
    assert page["Cache-Control"] == "no-store"
    assert "Mes cachets" in html and "123,45 €" in html
    assert "1 date sans montant" in html and "montant non renseigné" in html
    assert (
        reverse("my-fees", args=[person.pk])
        in client.get(reverse("my-space", args=[person.pk])).content.decode()
    )


def test_only_my_own_account_opens_the_page(client):
    person = _artist()
    url = reverse("my-fees", args=[person.pk])
    assert client.get(url).status_code == 302  # signed out

    client.force_login(_artist(tenant=person.tenant).user)

    assert client.get(url).status_code == 404


def test_a_secret_link_reaches_neither_the_amounts_nor_the_manifest(client):
    person = _artist()
    services.enable_team_space(person)

    html = client.get(reverse("team-space", args=[person.access_token])).content.decode()

    assert "/cachets/" not in html and "webmanifest" not in html
    assert client.get(f"/equipe/{person.access_token}/cachets/").status_code == 404


def test_the_account_pages_offer_a_valid_home_screen_manifest(client):
    person = _artist()
    client.force_login(person.user)

    html = client.get(reverse("my-space", args=[person.pk])).content.decode()

    assert 'rel="manifest"' in html and "brand/app.webmanifest" in html
    folder = Path(settings.BASE_DIR) / "static/brand"
    manifest = json.loads((folder / "app.webmanifest").read_text())
    assert manifest["start_url"] == reverse("my-spaces")
    assert all((folder / icon["src"]).is_file() for icon in manifest["icons"])
