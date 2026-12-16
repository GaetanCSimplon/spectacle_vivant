"""The free year and the end of a subscription, without any real call to Stripe."""

from datetime import timedelta
from unittest.mock import MagicMock

import pytest
import stripe
from django.urls import reverse
from django.utils import timezone

from apps.accounts.factories import UserFactory
from apps.tenants.factories import MembershipFactory, TenantFactory
from apps.tenants.models import Tenant
from apps.tenants.services import (
    cancel_deletion,
    create_tenant_for_user,
    purge_due_tenants,
    request_deletion,
)

pytestmark = pytest.mark.django_db


def _subscription(**fields):
    item = {"price": {"lookup_key": "pilotage_mensuel"}, "quantity": 1}
    return {
        "id": "sub_1",
        "customer": "cus_1",
        "status": "trialing",
        "trial_end": 1830000000,
        "cancel_at_period_end": False,
        "metadata": {"offre": "decouverte"},
        "items": {"data": [item | {"current_period_end": 1830000000}]},
    } | fields


@pytest.fixture
def api(monkeypatch, settings):
    settings.SUBSCRIPTIONS_ENABLED = True
    settings.STRIPE_SECRET_KEY = "sk_test"
    mock = MagicMock()
    mock.Customer.create.return_value = {"id": "cus_1"}
    mock.Price.list.return_value = {"data": [{"id": "price_1"}]}
    mock.Subscription.create.return_value = _subscription()
    mock.Subscription.retrieve.return_value = _subscription()
    mock.Subscription.list.return_value = {"data": []}
    for name in ("Customer", "Price", "Subscription"):
        monkeypatch.setattr(stripe, name, getattr(mock, name))
    return mock


def test_a_new_structure_gets_its_free_year(api):
    tenant = create_tenant_for_user(UserFactory(), name="Les Oiseaux")
    tenant.refresh_from_db()
    assert (tenant.plan, tenant.plan_offered) == ("decouverte", False)
    assert (tenant.stripe_customer_id, tenant.stripe_subscription_id) == ("cus_1", "sub_1")
    assert tenant.trial_ends_on
    api.Price.list.assert_called_once_with(lookup_keys=["pilotage_mensuel"], api_key="sk_test")
    sent = api.Subscription.create.call_args.kwargs
    assert sent["customer"] == "cus_1"
    assert sent["items"] == [{"price": "price_1"}]
    assert sent["trial_period_days"] == 365
    assert sent["trial_settings"] == {"end_behavior": {"missing_payment_method": "cancel"}}
    assert sent["metadata"] == {"offre": "decouverte"}


def test_with_subscriptions_off_stripe_is_not_called(api, settings):
    settings.SUBSCRIPTIONS_ENABLED = False
    tenant = create_tenant_for_user(UserFactory(), name="Les Oiseaux")
    assert (tenant.plan, tenant.plan_offered) == ("collectif", True)
    assert api.mock_calls == []


@pytest.mark.parametrize("broken", ["Customer.create", "Subscription.create"])
def test_stripe_down_never_stops_the_sign_up_and_the_admin_retries(api, admin_client, broken):
    resource, method = broken.split(".")
    call = getattr(getattr(api, resource), method)
    call.side_effect = stripe.APIConnectionError("down")
    tenant = create_tenant_for_user(UserFactory(), name="Les Oiseaux")
    assert (tenant.plan, tenant.plan_offered) == ("decouverte", False)
    assert tenant.stripe_subscription_id == ""

    call.side_effect = None
    data = {"action": "retry_discovery", "_selected_action": [tenant.pk]}
    for _attempt in range(2):
        admin_client.post(reverse("admin:tenants_tenant_changelist"), data)
    tenant.refresh_from_db()
    assert tenant.stripe_subscription_id == "sub_1"
    assert api.Customer.create.call_count == (2 if resource == "Customer" else 1)
    assert api.Subscription.create.call_count == (1 if resource == "Customer" else 2)


def test_a_retry_finds_the_subscription_already_made(api, admin_client):
    tenant = TenantFactory(plan_offered=False, stripe_customer_id="cus_1")
    create_tenant_for_user(UserFactory(), name="Autre")  # not selected
    api.reset_mock()
    api.Subscription.list.return_value = {"data": [_subscription(id="sub_9")]}
    tenant.memberships.create(user=UserFactory(), role="owner")
    admin_client.post(
        reverse("admin:tenants_tenant_changelist"),
        {"action": "retry_discovery", "_selected_action": [tenant.pk]},
    )
    tenant.refresh_from_db()
    assert tenant.stripe_subscription_id == "sub_9"
    api.Subscription.create.assert_not_called()


def _subscriber(**fields):
    return TenantFactory(plan_offered=False, stripe_subscription_id="sub_1", **fields)


def test_asking_for_deletion_stops_the_renewal(api):
    assert request_deletion(_subscriber())
    api.Subscription.modify.assert_called_once_with(
        "sub_1",
        cancel_at_period_end=True,
        metadata={"stopped_by": "deletion"},
        api_key="sk_test",
    )


def test_cancelling_the_deletion_restarts_what_the_deletion_stopped(api):
    api.Subscription.retrieve.return_value = _subscription(
        cancel_at_period_end=True, metadata={"stopped_by": "deletion"}
    )
    assert cancel_deletion(_subscriber())
    assert api.Subscription.modify.call_args.kwargs["cancel_at_period_end"] is False


def test_a_subscription_stopped_by_the_subscriber_is_left_alone(api):
    api.Subscription.retrieve.return_value = _subscription(cancel_at_period_end=True)
    tenant = _subscriber()
    request_deletion(tenant)
    cancel_deletion(tenant)
    api.Subscription.modify.assert_not_called()


def test_stripe_down_still_records_the_request(api):
    api.Subscription.retrieve.side_effect = stripe.APIConnectionError("down")
    tenant = _subscriber()
    assert not request_deletion(tenant)
    tenant.refresh_from_db()
    assert tenant.deletion_requested_at


def _due(**fields):
    return _subscriber(deletion_requested_at=timezone.now() - timedelta(days=31), **fields)


def test_the_purge_cancels_the_subscription(api):
    _due()
    assert purge_due_tenants() == 1
    api.Subscription.cancel.assert_called_once_with("sub_1", api_key="sk_test")


@pytest.mark.parametrize("broken", ["retrieve", "cancel"])
def test_the_purge_waits_for_stripe(api, broken):
    getattr(api.Subscription, broken).side_effect = stripe.APIConnectionError("down")
    tenant = _due()
    assert purge_due_tenants() == 0
    assert Tenant.objects.filter(pk=tenant.pk).exists()


def test_a_subscription_unknown_to_stripe_does_not_stop_the_purge(api):
    api.Subscription.retrieve.side_effect = stripe.InvalidRequestError(
        "No such subscription", "id", code="resource_missing"
    )
    _due()
    assert purge_due_tenants() == 1
    api.Subscription.cancel.assert_not_called()


def test_the_owner_is_warned_when_stripe_cannot_be_told(api, client):
    api.Subscription.retrieve.side_effect = stripe.APIConnectionError("down")
    membership = MembershipFactory(role="owner", tenant__stripe_subscription_id="sub_1")
    client.force_login(membership.user)
    response = client.post(reverse("tenants:cancel-deletion"), follow=True)
    assert "pas pu être réactivé" in response.content.decode()
    membership.user.set_password("un-mot-de-passe-solide")
    membership.user.save()
    client.force_login(membership.user)
    data = {"name": membership.tenant.name, "password": "un-mot-de-passe-solide"}
    response = client.post(reverse("tenants:delete"), data, follow=True)
    assert "pas pu être arrêté" in response.content.decode()
