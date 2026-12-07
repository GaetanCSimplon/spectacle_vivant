import zipfile
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts.models import Membership
from apps.finance.services import show_funding, show_paratge
from apps.tenants.data_export import build_export_zip, fundings_rows
from apps.tenants.factories import MembershipFactory
from apps.tenants.services import purge_tenant

from ..factories import ShowFactory, ShowFundingFactory
from ..models import Show, ShowFunding

pytestmark = pytest.mark.django_db

HTMX = {"HTTP_HX_REQUEST": "true"}


def _login(client, role=Membership.Role.OWNER):
    membership = MembershipFactory(role=role)
    client.force_login(membership.user)
    return membership.tenant


def _show(tenant, **fields):
    defaults = {"artist_fee": "250", "artists_count": 4, "creation_cost": "6000"}
    show = ShowFactory(tenant=tenant, planned_dates=12, **(defaults | fields))
    show.refresh_from_db()  # Decimal, not the strings given to the factory
    return show


def _url(show):
    return reverse("catalog:show-funding", args=[show.pk])


def _data(**overrides):
    data = {
        "action": "save",
        "kind": "creation_aid",
        "amount": "2000",
        "status": "acquired",
        "allocation": "creation",
    }
    return data | overrides


def test_owner_adds_changes_and_deletes_a_funding(client):
    show = _show(_login(client))

    response = client.post(_url(show), _data(), **HTMX)

    funding = ShowFunding.objects.get()
    assert (funding.tenant, funding.show) == (show.tenant, show)
    html = response.content.decode()
    assert 'id="model-card"' in html and "<html" not in html
    assert "Acquis : 2000,00 €" in html

    client.post(_url(show), _data(funding=funding.pk, amount="3000"), **HTMX)
    funding.refresh_from_db()
    assert funding.amount == Decimal("3000")

    client.post(_url(show), _data(funding=funding.pk, action="delete"), **HTMX)
    assert not ShowFunding.objects.exists()


def test_without_javascript_the_post_comes_back_to_the_show(client):
    show = _show(_login(client))

    assert client.post(_url(show), _data()).url == show.get_absolute_url()
    refused = client.post(_url(show), _data(amount="-1"))
    assert refused.status_code == 200 and b"<html" in refused.content


@pytest.mark.parametrize("amount", ["-1", "0", ""])
def test_a_wrong_amount_is_refused_and_the_line_is_unchanged(client, amount):
    show = _show(_login(client))
    funding = ShowFundingFactory(show=show)

    response = client.post(_url(show), _data(funding=funding.pk, amount=amount), **HTMX)

    assert response.status_code == 200
    assert "<details open>" in response.content.decode()
    assert "1000,00 €" in response.content.decode()
    funding.refresh_from_db()
    assert funding.amount == Decimal("1000")


def test_a_member_cannot_see_or_change_the_funding(client):
    show = _show(_login(client, Membership.Role.MEMBER))
    funding = ShowFundingFactory(show=show)

    assert client.post(_url(show), _data(funding=funding.pk, action="delete")).status_code == 403
    assert b"Financements" not in client.get(show.get_absolute_url()).content
    assert ShowFunding.objects.filter(pk=funding.pk).exists()


def test_another_tenant_gets_404_and_sees_nothing(client):
    theirs = ShowFundingFactory(amount="4321")
    mine = _show(_login(client))

    assert client.post(_url(theirs.show), _data()).status_code == 404
    for funding_id in (theirs.pk, "abc"):
        data = _data(funding=funding_id, action="delete")
        assert client.post(_url(mine), data).status_code == 404
    assert b"4321" not in client.get(mine.get_absolute_url()).content
    assert fundings_rows(mine.tenant)[1] == []
    assert ShowFunding.objects.count() == 1


def test_a_funding_of_another_show_of_mine_is_not_changed_through_this_one(client):
    tenant = _login(client)
    funding = ShowFundingFactory(show=_show(tenant))

    data = _data(funding=funding.pk, action="delete")

    assert client.post(_url(_show(tenant)), data).status_code == 404


def test_only_the_acquired_funding_counts():
    show = _show(MembershipFactory().tenant)
    ShowFundingFactory(show=show, amount="2000", status="requested")
    ShowFundingFactory(show=show, amount="500", status="planned")

    assert show_funding(show)["pending"] == Decimal("2500")
    assert show_paratge(show)[0].amortisation == Decimal("500.00")  # spec §4.3, case 1

    ShowFunding.objects.filter(amount="2000").update(status="acquired")
    assert show_paratge(show)[0].amortisation == Decimal("333.33")  # case 2


@pytest.mark.parametrize(
    ("choice", "support"), [("carry", "166.67"), ("keep", "0.00"), ("later", "0.00")]
)
def test_the_surplus_counts_only_when_carried(client, choice, support):
    show = _show(_login(client))
    ShowFundingFactory(show=show, amount="8000")
    assert "dépassent son coût de 2000,00" in client.get(show.get_absolute_url()).content.decode()

    client.post(_url(show), {"action": "surplus", "surplus_choice": choice}, **HTMX)

    show.refresh_from_db()
    assert show_paratge(show)[0].support == Decimal(support)


def test_no_surplus_no_question_and_a_forged_choice_is_ignored(client):
    show = _show(_login(client))

    assert b"surplus_choice" not in client.get(show.get_absolute_url()).content
    client.post(_url(show), {"action": "surplus", "surplus_choice": "nope"}, **HTMX)
    show.refresh_from_db()
    assert show.surplus_choice == Show.SurplusChoice.LATER


def test_touring_funding_needs_the_planned_dates():
    show = ShowFactory(artist_fee="250", artists_count=4)
    show.refresh_from_db()
    ShowFundingFactory(show=show, allocation="touring")

    result, missing = show_paratge(show)

    assert result is None and len(missing) == 1


def test_export_is_for_the_owner_and_account_deletion_takes_the_funding():
    funding = ShowFundingFactory()
    tenant = funding.tenant

    assert fundings_rows(tenant)[1][0][2] == "1000,00"
    for private in (True, False):
        with zipfile.ZipFile(build_export_zip(tenant, include_private=private)) as archive:
            assert ("financements.csv" in archive.namelist()) is private

    purge_tenant(tenant)
    assert not ShowFunding.objects.exists()
