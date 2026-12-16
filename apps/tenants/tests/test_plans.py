import importlib

import pytest
from django.apps import apps as django_apps
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory
from django.urls import reverse
from django.views import View

from apps.accounts.factories import UserFactory
from apps.accounts.models import Membership
from apps.addressbook.factories import ContactFactory
from apps.catalog.factories import ShowFactory
from apps.core.views import PlanFeatureRequiredMixin
from apps.gigs.factories import GigFactory
from apps.tenants.factories import PersonFactory, TenantFactory
from apps.tenants.models import Tenant
from apps.tenants.plans import has_feature, limit_reached, usage

pytestmark = pytest.mark.django_db

Plan = Tenant.Plan


def test_a_new_structure_is_collectif():
    assert TenantFactory().plan == Plan.COLLECTIF


@pytest.mark.parametrize(
    ("plan", "radar", "paratge"),
    [
        (Plan.DECOUVERTE, False, False),
        (Plan.PILOTAGE, True, False),
        (Plan.COLLECTIF, True, True),
    ],
)
def test_each_plan_gives_its_features(plan, radar, paratge):
    tenant = TenantFactory(plan=plan)
    assert has_feature(tenant, "radar") is radar
    assert has_feature(tenant, "paratge") is paratge


def test_decouverte_limits_and_the_others_have_none():
    tenant = TenantFactory(plan=Plan.DECOUVERTE)
    ShowFactory(tenant=tenant)
    assert limit_reached(tenant, "shows")
    assert not limit_reached(tenant, "gigs")
    other = TenantFactory(plan=Plan.PILOTAGE)
    ShowFactory(tenant=other)
    ShowFactory(tenant=other)
    assert not limit_reached(other, "shows")


def test_usage_counts_only_the_current_structure():
    tenant, other = TenantFactory(), TenantFactory()
    GigFactory(tenant=tenant)
    ContactFactory(tenant=tenant)
    Membership.objects.create(user=UserFactory(), tenant=tenant, role="owner")
    PersonFactory(tenant=tenant, user=UserFactory())
    PersonFactory(tenant=tenant)  # no account: not an access
    for _ in range(3):
        GigFactory(tenant=other)
        ContactFactory(tenant=other)
        ShowFactory(tenant=other)
    assert usage(tenant) == {
        "gigs": 1,
        "contacts": 1,
        "shows": 1,
        "accesses": 2,
    }  # the gig factory made a show


def test_the_data_migration_puts_existing_structures_in_collectif():
    TenantFactory(plan="free")
    migration = importlib.import_module("apps.tenants.migrations.0026_plan_choices")
    migration.everyone_to_collectif(django_apps, None)
    assert set(Tenant.objects.values_list("plan", flat=True)) == {"collectif"}


class _View(PlanFeatureRequiredMixin, View):
    required_feature = "radar"

    def get(self, request):
        return "ok"

    http_method_names = ["get"]


def _dispatch(tenant):
    request = RequestFactory().get("/")
    request.user = UserFactory()
    request.tenant = tenant
    try:
        return _View().dispatch(request)
    except PermissionDenied:
        return "denied"


def test_the_mixin_refuses_a_plan_without_the_feature():
    assert _dispatch(TenantFactory(plan=Plan.DECOUVERTE)) == "denied"
    assert _dispatch(TenantFactory(plan=Plan.PILOTAGE)) == "ok"


def _login(client, tenant, role):
    user = UserFactory()
    Membership.objects.create(user=user, tenant=tenant, role=role)
    client.force_login(user)


def test_the_account_page_shows_the_plan_and_its_own_usage(client):
    tenant, other = TenantFactory(plan=Plan.DECOUVERTE), TenantFactory()
    GigFactory(tenant=tenant)
    for _ in range(4):
        GigFactory(tenant=other)
    _login(client, tenant, Membership.Role.OWNER)
    response = client.get(reverse("tenants:account"))
    assert response.status_code == 200
    assert ("Dates à venir", 1, 10) in [(str(a), b, c) for a, b, c in response.context["plan_rows"]]
    assert "Votre formule : Découverte" in response.content.decode()


def test_a_manager_cannot_open_the_account_page(client):
    tenant = TenantFactory()
    _login(client, tenant, Membership.Role.MEMBER)
    assert client.get(reverse("tenants:account")).status_code == 403
