"""Copies a Stripe subscription onto its structure. Stripe is the reference for a subscriber."""

import logging
from datetime import UTC, datetime

from django.utils import timezone

from .models import Tenant

logger = logging.getLogger(__name__)

# past_due keeps the access while Stripe retries the payment.
_PAYING = {"active", "trialing", "past_due"}
_STOPPED = {"canceled", "unpaid", "paused"}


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
