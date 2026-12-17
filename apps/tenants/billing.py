"""Copies a Stripe subscription onto its structure. Stripe is the reference for a subscriber."""

import logging
from datetime import UTC, datetime

import stripe
from django.conf import settings
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Tenant

logger = logging.getLogger(__name__)

# past_due keeps the access while Stripe retries the payment.
_PAYING = {"active", "trialing", "past_due"}
_STOPPED = {"canceled", "unpaid", "paused"}

DISCOVERY_PRICE = "pilotage_mensuel"
DISCOVERY_DAYS = 365

# Stripe waits 80 s by default: longer than a web request may last.
stripe.default_http_client = stripe.RequestsClient(timeout=10)


def is_blocked(tenant):
    """The subscription ended without a new one: the data stays, the access is closed."""
    return not tenant.plan_offered and tenant.subscription_status in _STOPPED


def open_link(link):
    """A secret link (or None) of a blocked structure answers like an unknown one."""
    return None if link is not None and is_blocked(link.tenant) else link


def _day(timestamp):
    return timezone.localdate(datetime.fromtimestamp(timestamp, UTC)) if timestamp else None


def sync_subscription(tenant, subscription):
    """Set the plan of `tenant` from a subscription (Stripe object or dict). Idempotent.

    Only `[]` and `in` are used on it: a StripeObject is not a dict.
    """
    status = subscription["status"]
    if tenant.plan_offered:
        return
    # The end of a former subscription must not cut off the one that replaced it.
    if tenant.stripe_subscription_id not in ("", subscription["id"]) and status not in _PAYING:
        return
    if status not in _PAYING | _STOPPED:  # first payment not completed: nothing to change yet
        return

    changes = {
        "stripe_customer_id": subscription["customer"],
        "stripe_subscription_id": subscription["id"],
        "subscription_status": status,
    }
    if status in _PAYING:
        formula, extra, period_end = None, 0, None
        for item in subscription["items"]["data"]:
            key = item["price"]["lookup_key"] or ""
            if key.startswith("acces_sup_"):
                extra += item["quantity"]
            elif key.startswith(("pilotage_", "collectif_")):
                formula = Tenant.Plan(key.split("_")[0])
                period_end = item["current_period_end"]
        if formula is None:
            logger.error("Subscription %s has no known price.", subscription["id"])
            return
        if extra and formula != Tenant.Plan.COLLECTIF:
            logger.error("Subscription %s: artist option without Collectif.", subscription["id"])
            extra = 0
        metadata = subscription["metadata"]
        discovery = "offre" in metadata and metadata["offre"] == "decouverte"
        # The free year is a trial on Pilotage that only gives Découverte.
        if discovery and status == "trialing" and formula == Tenant.Plan.PILOTAGE:
            formula = Tenant.Plan.DECOUVERTE
        changes |= {
            "plan": formula,
            "extra_artist_accesses": extra,
            "trial_ends_on": _day(subscription["trial_end"]) if status == "trialing" else None,
            "current_period_ends_on": _day(period_end),
        }

    for field, value in changes.items():
        setattr(tenant, field, value)
    tenant.save(update_fields=list(changes))


def start_discovery(tenant, email):
    """Create the free year at Stripe (a trial without a card). Safe to run again."""
    if tenant.plan_offered or tenant.stripe_subscription_id:
        return
    key = settings.STRIPE_SECRET_KEY
    if tenant.stripe_customer_id:  # a former attempt may have got as far as the subscription
        former = stripe.Subscription.list(
            customer=tenant.stripe_customer_id, status="all", limit=1, api_key=key
        )["data"]
        if former:
            sync_subscription(tenant, former[0])
            return
    else:
        customer = stripe.Customer.create(
            name=tenant.name, email=email, metadata={"tenant_id": str(tenant.pk)}, api_key=key
        )
        # Saved before the subscription: this is how the webhook finds the structure.
        tenant.stripe_customer_id = customer["id"]
        tenant.save(update_fields=["stripe_customer_id"])
    prices = stripe.Price.list(lookup_keys=[DISCOVERY_PRICE], api_key=key)["data"]
    if not prices:
        raise stripe.StripeError(f"No price with the lookup key {DISCOVERY_PRICE}.")
    subscription = stripe.Subscription.create(
        customer=tenant.stripe_customer_id,
        items=[{"price": prices[0]["id"]}],
        trial_period_days=DISCOVERY_DAYS,
        trial_settings={"end_behavior": {"missing_payment_method": "cancel"}},
        metadata={"offre": "decouverte"},
        idempotency_key=f"discovery-{tenant.stripe_customer_id}",
        api_key=key,
    )
    sync_subscription(tenant, subscription)


def send_trial_reminder(tenant, url):
    """E-mail the owner before the end of the trial. False if it could not be sent."""
    owner = tenant.memberships.filter(role="owner").select_related("user").first()
    if owner is None:
        return False
    mail = EmailMessage(
        subject="[Bòrd Pro] Votre essai gratuit se termine bientôt",
        body=render_to_string("tenants/trial_reminder_email.txt", {"tenant": tenant, "url": url}),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[owner.user.email],
    )
    try:
        mail.send()
    except OSError as error:  # never log the address (CLAUDE.md §6.3)
        logger.error("A trial reminder could not be sent (%s).", type(error).__name__)
        return False
    return True


def stop_renewal(tenant):
    """The structure asked to be deleted: nothing more is charged after the paid period."""
    if not tenant.stripe_subscription_id:
        return
    key = settings.STRIPE_SECRET_KEY
    subscription = stripe.Subscription.retrieve(tenant.stripe_subscription_id, api_key=key)
    # Already stopped by the subscriber: left unmarked, so that we never restart it.
    if subscription["status"] == "canceled" or subscription["cancel_at_period_end"]:
        return
    stripe.Subscription.modify(
        tenant.stripe_subscription_id,
        cancel_at_period_end=True,
        metadata={"stopped_by": "deletion"},
        api_key=key,
    )


def resume_renewal(tenant):
    """The deletion is cancelled: undo stop_renewal, and only that."""
    if not tenant.stripe_subscription_id:
        return
    key = settings.STRIPE_SECRET_KEY
    subscription = stripe.Subscription.retrieve(tenant.stripe_subscription_id, api_key=key)
    metadata = subscription["metadata"]
    if subscription["status"] == "canceled" or "stopped_by" not in metadata:
        return
    stripe.Subscription.modify(
        tenant.stripe_subscription_id,
        cancel_at_period_end=False,
        metadata={"stopped_by": ""},
        api_key=key,
    )


def cancel_subscription(tenant):
    """End the subscription now, before the structure is purged."""
    if not tenant.stripe_subscription_id:
        return
    key = settings.STRIPE_SECRET_KEY
    try:
        subscription = stripe.Subscription.retrieve(tenant.stripe_subscription_id, api_key=key)
    except stripe.InvalidRequestError as error:
        if error.code == "resource_missing":  # e.g. left over from test mode
            return
        raise
    if subscription["status"] != "canceled":
        stripe.Subscription.cancel(tenant.stripe_subscription_id, api_key=key)


# Shown on the account page only: Stripe charges its own prices, found by lookup key.
PRICES = {"pilotage": (20, 216), "collectif": (30, 324)}
MAX_EXTRA_ACCESSES = 20


def is_subscribed(tenant):
    """A paying subscription runs: changes go through the Stripe portal, not a new Checkout."""
    status = tenant.subscription_status
    return status in {"active", "past_due"} or (
        status == "trialing" and tenant.plan != "decouverte"
    )


def portal_url(tenant, return_url):
    session = stripe.billing_portal.Session.create(
        customer=tenant.stripe_customer_id,
        return_url=return_url,
        api_key=settings.STRIPE_SECRET_KEY,
    )
    return session["url"]


def checkout_url(tenant, email, plan, period, extra, success_url, cancel_url):
    """Stripe Checkout for `plan` (pilotage or collectif) and `period` (mensuel or annuel).

    The artist option only goes with Collectif, in the same period (a Stripe rule).
    """
    key = settings.STRIPE_SECRET_KEY
    wanted = {f"{plan}_{period}": 1}
    if extra and plan == "collectif":
        wanted[f"acces_sup_{period}"] = extra
    prices = {
        price["lookup_key"]: price["id"]
        for price in stripe.Price.list(lookup_keys=list(wanted), api_key=key)["data"]
    }
    if set(prices) != set(wanted):
        raise stripe.StripeError(f"Missing prices: {set(wanted) - set(prices)}.")
    who = (
        {"customer": tenant.stripe_customer_id}
        if tenant.stripe_customer_id
        else {"customer_email": email}
    )
    session = stripe.checkout.Session.create(
        mode="subscription",
        line_items=[
            {"price": prices[name], "quantity": quantity} for name, quantity in wanted.items()
        ],
        client_reference_id=str(tenant.pk),
        subscription_data={"metadata": {"offre": plan}},
        success_url=success_url,
        cancel_url=cancel_url,
        api_key=key,
        **who,
    )
    return session["url"]
