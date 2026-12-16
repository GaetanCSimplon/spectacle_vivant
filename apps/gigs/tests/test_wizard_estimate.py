"""Paratge at the price step of the wizard (PAR-01) and the rates a show can replace."""

from decimal import Decimal as D

import pytest
from django.urls import reverse

from apps.accounts.models import Membership
from apps.addressbook.factories import PromoterFactory, VenueFactory
from apps.catalog.factories import ShowFactory
from apps.catalog.forms import ShowForm
from apps.finance.services import show_paratge
from apps.tenants import data_export
from apps.tenants.factories import MembershipFactory, TenantFactory
from apps.tenants.models import Tenant

pytestmark = pytest.mark.django_db

MODEL = {"artists_count": 4, "artist_fee": D("250"), "technical_cost": D("300")}


def _at_price_step(client, role=Membership.Role.OWNER, plan=None, **show_fields):
    membership = MembershipFactory(role=role)
    tenant = membership.tenant
    if plan:
        tenant.plan = plan
        tenant.save()
    client.force_login(membership.user)
    show = ShowFactory(tenant=tenant, **(show_fields or MODEL))
    promoter = PromoterFactory(tenant=tenant)
    venue = VenueFactory(tenant=tenant)
    client.post(reverse("gigs:wizard-show"), {"mode": "existing", "show": show.pk})
    client.post(reverse("gigs:wizard-promoter"), {"mode": "existing", "promoter": promoter.pk})
    client.post(reverse("gigs:wizard-venue"), {"mode": "existing", "venue": venue.pk})
    return show


def _estimate(client, price):
    return client.get(reverse("gigs:wizard-estimate"), {"price": price}, HTTP_HX_REQUEST="true")


def test_the_estimate_follows_the_price_and_saves_nothing(client):
    show = _at_price_step(client)

    low, high = _estimate(client, "1000"), _estimate(client, "2500")

    assert (low.context["estimate"].balance, high.context["estimate"].balance) == (
        D("-800.00"),
        D("625.00"),
    )
    assert low.context["estimate"].verdict != high.context["estimate"].verdict
    assert "gigs/wizard/wizard_base.html" not in [t.name for t in high.templates]
    assert not show.gigs.exists()
    page = client.get(reverse("gigs:wizard-details")).content.decode()
    assert reverse("gigs:wizard-estimate") in page and 'aria-live="polite"' in page


@pytest.mark.parametrize("price", ["", "abc", "-5"])
def test_an_unusable_price_gives_no_figure(client, price):
    _at_price_step(client)

    response = _estimate(client, price)

    assert response.status_code == 200 and "estimate" not in response.context


@pytest.mark.parametrize(("price", "accepted"), [("-5", False), ("0", True)])
def test_the_price_step_refuses_a_negative_price(client, price, accepted):
    _at_price_step(client)

    response = client.post(reverse("gigs:wizard-details"), {"date": "2027-03-20", "price": price})

    assert (response.status_code == 302) == accepted
    assert ("Le prix ne peut pas être négatif." in response.content.decode()) != accepted


def test_a_show_without_a_model_lists_what_is_missing(client):
    _at_price_step(client, title="Sans modèle")

    response = _estimate(client, "1000")

    assert response.context["estimate"] is None and response.context["missing"]


def test_no_panel_for_a_manager(client):
    _at_price_step(client, role=Membership.Role.MEMBER)

    page = client.get(reverse("gigs:wizard-details")).content.decode()

    assert "price-estimate" not in page
    assert _estimate(client, "1000").status_code == 403


def test_below_collectif_the_panel_gives_the_light_only(client):
    _at_price_step(client, plan=Tenant.Plan.PILOTAGE)

    page = _estimate(client, "1000").content.decode()

    assert "Paratge : Perte" in page and "Disponible avec Collectif" in page
    assert "Solde prévisionnel" not in page and "-800" not in page


def test_a_show_of_another_structure_in_the_session_is_not_found(client):
    _at_price_step(client)
    session = client.session
    data = session["gig_wizard"]
    data["show_id"] = ShowFactory(**MODEL).pk
    session["gig_wizard"] = data
    session.save()

    assert _estimate(client, "1000").status_code == 404


def test_the_rates_of_the_show_replace_those_of_the_structure():
    show = ShowFactory(**MODEL)
    default = show_paratge(show, price=D("2500"))[0]

    show.contingency_rate, show.safety_rate = D("0"), D("0")
    own = show_paratge(show, price=D("2500"))[0]

    # The structure keeps 5 %; 0 on the show is a value, not "empty".
    assert own.balance - default.balance == D("125.00")
    assert own.advised_price == own.floor_price


def _show_form(tenant, is_owner=True, **values):
    data = {"title": "T", "duration_minutes": 60, "default_price": "900"} | values
    show = ShowFactory(tenant=tenant, contingency_rate=D("0.20"))
    return ShowForm(data, instance=show, tenant=tenant, is_owner=is_owner)


def test_the_show_form_stores_percents_as_fractions_within_bounds():
    tenant = TenantFactory()
    form = _show_form(tenant, contingency_percent="8", safety_percent="")

    assert form.is_valid(), form.errors
    show = form.save()
    assert (show.contingency_rate, show.safety_rate) == (D("0.08"), None)
    assert not _show_form(tenant, safety_percent="101").is_valid()

    member_form = _show_form(tenant, is_owner=False, contingency_percent="8")
    assert member_form.is_valid() and member_form.save().contingency_rate == D("0.20")


def test_the_owner_export_has_the_rates():
    show = ShowFactory(safety_rate=D("0.15"))

    header, rows = data_export.shows_rows(show.tenant, include_private=True)

    assert header[-2:] == ["Provision pour imprévus (%)", "Marge de sécurité (%)"]
    assert rows[0][-2:] == ["", 15]
