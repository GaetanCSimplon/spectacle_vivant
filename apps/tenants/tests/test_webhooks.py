import hashlib
import hmac
import json
import time

import pytest
import stripe
from django.urls import reverse

from apps.core.sentry import scrub_event
from apps.tenants.factories import TenantFactory
from apps.tenants.models import Tenant

pytestmark = pytest.mark.django_db
Plan = Tenant.Plan
SECRET = "whsec_test"


@pytest.fixture(autouse=True)
def stripe_settings(settings):
    settings.STRIPE_WEBHOOK_SECRET = SECRET
    settings.STRIPE_SECRET_KEY = "sk_test"


@pytest.fixture
def at_stripe(monkeypatch):
    """The subscriptions as Stripe holds them now."""
    subscriptions = {}

    def retrieve(sub_id, **kwargs):
        return stripe.Subscription.construct_from(subscriptions[sub_id], "sk_test")

    monkeypatch.setattr(stripe.Subscription, "retrieve", retrieve)
    return subscriptions


def _subscription(key="pilotage_mensuel", status="active", sub_id="sub_1", customer="cus_1"):
    item = {"price": {"lookup_key": key}, "quantity": 1, "current_period_end": 1830000000}
    return {
        "id": sub_id,
        "customer": customer,
        "status": status,
        "trial_end": None,
        "metadata": {},
        "items": {"data": [item]},
    }


def _send(client, kind, obj, secret=SECRET):
    body = json.dumps({"id": "evt_1", "object": "event", "type": kind, "data": {"object": obj}})
    stamp = int(time.time())
    signature = hmac.new(secret.encode(), f"{stamp}.{body}".encode(), hashlib.sha256).hexdigest()
    return client.post(
        reverse("stripe-webhook"),
        body,
        content_type="application/json",
        headers={"Stripe-Signature": f"t={stamp},v1={signature}"},
    )


def _checkout(tenant, sub_id="sub_1"):
    return {
        "mode": "subscription",
        "client_reference_id": str(tenant.pk),
        "customer": "cus_1",
        "subscription": sub_id,
    }


def test_a_bad_or_missing_signature_is_refused(client, at_stripe):
    tenant = TenantFactory(plan_offered=False, stripe_customer_id="cus_1")
    at_stripe["sub_1"] = _subscription()
    kind = "customer.subscription.updated"
    assert _send(client, kind, at_stripe["sub_1"], secret="whsec_other").status_code == 400
    response = client.post(reverse("stripe-webhook"), "{}", content_type="application/json")
    assert response.status_code == 400
    tenant.refresh_from_db()
    assert tenant.stripe_subscription_id == ""


def test_without_a_secret_the_page_does_not_exist(client, settings):
    settings.STRIPE_WEBHOOK_SECRET = ""
    assert _send(client, "customer.subscription.updated", {}, secret="").status_code == 404


def test_only_post_is_accepted(client):
    assert client.get(reverse("stripe-webhook")).status_code == 405


def test_no_csrf_token_is_asked(at_stripe):
    from django.test import Client

    strict = Client(enforce_csrf_checks=True)
    assert _send(strict, "invoice.paid", {}).status_code == 200


def test_the_plan_is_read_at_stripe_and_twice_gives_the_same(client, at_stripe):
    tenant = TenantFactory(plan_offered=False, stripe_customer_id="cus_1")
    other = TenantFactory(plan_offered=False, stripe_customer_id="cus_2")
    at_stripe["sub_1"] = _subscription("collectif_mensuel")
    stale = _subscription("pilotage_mensuel")  # an old message, arriving late
    for _ in range(2):
        assert _send(client, "customer.subscription.updated", stale).status_code == 200
    tenant.refresh_from_db()
    assert (tenant.plan, tenant.stripe_subscription_id) == (Plan.COLLECTIF, "sub_1")
    untouched = Tenant.objects.get(pk=other.pk)
    assert (untouched.plan, untouched.stripe_subscription_id) == (other.plan, "")


def test_an_unknown_customer_touches_nothing(client, at_stripe):
    tenant = TenantFactory(plan_offered=False)  # no Stripe customer yet
    for customer in ("cus_unknown", "", None):
        obj = _subscription(customer=customer)
        assert _send(client, "customer.subscription.created", obj).status_code == 200
    tenant.refresh_from_db()
    assert tenant.stripe_subscription_id == ""


@pytest.mark.parametrize("subscription_first", [False, True])
def test_a_completed_checkout_takes_an_offered_structure_to_stripe(
    client, at_stripe, subscription_first
):
    tenant = TenantFactory()
    other = TenantFactory()
    assert tenant.plan_offered
    at_stripe["sub_1"] = _subscription("pilotage_annuel")
    if subscription_first:  # the structure is not known yet: nothing happens
        _send(client, "customer.subscription.created", at_stripe["sub_1"])
    assert _send(client, "checkout.session.completed", _checkout(tenant)).status_code == 200
    tenant.refresh_from_db()
    other.refresh_from_db()
    assert (tenant.plan, tenant.plan_offered) == (Plan.PILOTAGE, False)
    assert (tenant.stripe_customer_id, tenant.stripe_subscription_id) == ("cus_1", "sub_1")
    assert (other.plan_offered, other.stripe_customer_id) == (True, "")


def test_other_messages_leave_an_offered_structure_alone(client, at_stripe):
    tenant = TenantFactory(stripe_customer_id="cus_1")
    plan = tenant.plan
    at_stripe["sub_1"] = _subscription()
    _send(client, "customer.subscription.deleted", at_stripe["sub_1"])
    tenant.refresh_from_db()
    assert (tenant.plan, tenant.plan_offered) == (plan, True)


def test_a_checkout_from_a_payment_link_is_ignored(client, at_stripe):
    tenant = TenantFactory()
    session = _checkout(tenant) | {"client_reference_id": None}
    assert _send(client, "checkout.session.completed", session).status_code == 200
    tenant.refresh_from_db()
    assert tenant.plan_offered


def test_the_message_is_not_sent_to_sentry():
    url = "https://app.bordpro.fr/stripe/webhook/"
    event = {"request": {"url": url, "data": {"email": "a@example.org"}}}
    assert scrub_event(event) == {"request": {"url": url}}


def test_when_stripe_does_not_answer_nothing_changes(client, monkeypatch):
    def down(*args, **kwargs):
        raise stripe.APIConnectionError("down")

    monkeypatch.setattr(stripe.Subscription, "retrieve", down)
    client.raise_request_exception = False
    tenant = TenantFactory()
    # A 500 makes Stripe send the message again later.
    assert _send(client, "checkout.session.completed", _checkout(tenant)).status_code == 500
    tenant.refresh_from_db()
    assert (tenant.plan_offered, tenant.stripe_customer_id) == (True, "")


def test_the_trial_reminder_goes_to_the_right_owner(client, at_stripe):
    from django.core import mail

    from apps.accounts.factories import UserFactory
    from apps.accounts.models import Membership

    tenant = TenantFactory(plan_offered=False, stripe_customer_id="cus_1")
    other = TenantFactory(plan_offered=False, stripe_customer_id="cus_2")
    offered = TenantFactory(stripe_customer_id="cus_3")
    users = [UserFactory() for _ in range(3)]
    for user, structure in zip(users, (tenant, other, offered), strict=True):
        Membership.objects.create(user=user, tenant=structure, role="owner")
    for customer in ("cus_1", "cus_3", "cus_unknown"):
        obj = _subscription(customer=customer)
        assert _send(client, "customer.subscription.trial_will_end", obj).status_code == 200
    assert [m.to for m in mail.outbox] == [[users[0].email]]


def test_paying_ends_the_former_free_year_trial(client, at_stripe, monkeypatch):
    cancelled = []
    monkeypatch.setattr(
        stripe.Subscription, "cancel", lambda sub_id, **kw: cancelled.append(sub_id)
    )
    tenant = TenantFactory(
        plan_offered=False, stripe_customer_id="cus_1", stripe_subscription_id="sub_old"
    )
    at_stripe["sub_new"] = _subscription("pilotage_annuel", sub_id="sub_new")
    assert (
        _send(client, "checkout.session.completed", _checkout(tenant, "sub_new")).status_code == 200
    )
    tenant.refresh_from_db()
    assert (tenant.stripe_subscription_id, cancelled) == ("sub_new", ["sub_old"])
    # The same message again: nothing more to end.
    _send(client, "checkout.session.completed", _checkout(tenant, "sub_new"))
    assert cancelled == ["sub_old"]
