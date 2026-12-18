from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts.factories import UserFactory
from apps.accounts.models import Membership
from apps.tenants.factories import TenantFactory

pytestmark = pytest.mark.django_db

DATA = {"charges_percent": "50", "contingency_percent": "0", "safety_percent": "15"}


def _login(client, tenant, role=Membership.Role.OWNER):
    user = UserFactory()
    Membership.objects.create(user=user, tenant=tenant, role=role)
    client.force_login(user)


def test_the_owner_reads_and_saves_the_rates_in_percent(client):
    tenant, other = TenantFactory(), TenantFactory()
    _login(client, tenant)
    url = reverse("tenants:paratge")

    initial = client.get(url).context["form"].initial
    assert [initial[name] for name in DATA] == [45, 5, 10]

    assert client.post(url, DATA).status_code == 302
    tenant.refresh_from_db()
    other.refresh_from_db()
    assert tenant.employer_cost_rate == Decimal("0.50")
    assert tenant.contingency_rate == Decimal("0")
    assert tenant.safety_rate == Decimal("0.15")
    assert other.employer_cost_rate == Decimal("0.45")


@pytest.mark.parametrize("value", ["-1", "101", "4.5", ""])
def test_a_wrong_percentage_is_refused(client, value):
    tenant = TenantFactory()
    _login(client, tenant)

    response = client.post(reverse("tenants:paratge"), {**DATA, "safety_percent": value})

    assert "safety_percent" in response.context["form"].errors
    tenant.refresh_from_db()
    assert tenant.employer_cost_rate == Decimal("0.45")


def test_a_member_gets_a_403(client):
    tenant = TenantFactory()
    _login(client, tenant, Membership.Role.MEMBER)
    url = reverse("tenants:paratge")

    assert client.get(url).status_code == 403
    assert client.post(url, DATA).status_code == 403
    tenant.refresh_from_db()
    assert tenant.employer_cost_rate == Decimal("0.45")


def test_the_example_comes_from_the_single_formula_and_is_an_estimation(client):
    from apps.finance.services import paratge_example

    tenant = TenantFactory()
    _login(client, tenant)
    url = reverse("tenants:paratge")

    result = paratge_example(tenant)
    # Default rates: 200 x 1.45 / 0.95 and the safety margin of 10 %.
    assert result.floor_price == Decimal("305.26")
    page = client.get(url).content.decode()
    assert "200 € brut" in page and "estimation" in page
    assert "305,26" in page and f"{result.advised_price}".replace(".", ",") in page

    client.post(url, DATA)
    tenant.refresh_from_db()
    assert paratge_example(tenant).floor_price == Decimal("300.00")
    assert "300,00" in client.get(url).content.decode()
