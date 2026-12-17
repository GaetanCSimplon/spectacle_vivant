"""The messages Stripe sends us. Public page: the signature is the only proof of origin."""

import logging

import stripe
from django.conf import settings
from django.db import transaction
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .billing import send_trial_reminder, sync_subscription
from .models import Tenant

logger = logging.getLogger(__name__)

SUBSCRIPTION_EVENTS = {
    "customer.subscription.created",
    "customer.subscription.updated",
    "customer.subscription.deleted",
}


@csrf_exempt
@require_POST
def stripe_webhook(request):
    # With an empty secret anyone could sign a message.
    if not settings.STRIPE_WEBHOOK_SECRET:
        raise Http404
    try:
        event = stripe.Webhook.construct_event(
            request.body,
            request.headers.get("Stripe-Signature", ""),
            settings.STRIPE_WEBHOOK_SECRET,
        )
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponseBadRequest()

    # Only `[]` is used on it: a StripeObject is not a dict.
    data = event["data"]["object"]
    if event["type"] == "checkout.session.completed":
        _attach(data)
    elif event["type"] == "customer.subscription.trial_will_end":
        _remind(request, data["customer"])
    elif event["type"] in SUBSCRIPTION_EVENTS:
        _copy(data["id"], stripe_customer_id=data["customer"])
    return HttpResponse()


def _attach(session):
    """A payment made from the app: its structure now follows Stripe, even if it was offered."""
    reference = session["client_reference_id"] or ""
    # No reference: a payment link, which the app does not use.
    if session["mode"] != "subscription" or not reference.isdecimal():
        return
    _copy(session["subscription"], paid=True, pk=int(reference))


def _copy(subscription_id, paid=False, **lookup):
    """Read the subscription again at Stripe: messages may come late, twice or in any order."""
    if not all(lookup.values()):
        return
    with transaction.atomic():
        # Locked before reading Stripe, so that an older answer is never written last.
        tenant = Tenant.objects.select_for_update().filter(**lookup).first()
        if tenant is None:
            return
        subscription = stripe.Subscription.retrieve(
            subscription_id, api_key=settings.STRIPE_SECRET_KEY
        )
        former = tenant.stripe_subscription_id
        if paid:
            tenant.plan_offered = False
            tenant.stripe_customer_id = subscription["customer"]
            tenant.save(update_fields=["plan_offered", "stripe_customer_id"])
        sync_subscription(tenant, subscription)
        if paid and former and former != subscription["id"]:
            _end_former(former)


def _end_former(subscription_id):
    """The structure paid for a new subscription: its free-year trial must not run on."""
    try:
        stripe.Subscription.cancel(subscription_id, api_key=settings.STRIPE_SECRET_KEY)
    except stripe.InvalidRequestError as error:
        if error.code != "resource_missing":
            raise


def _remind(request, customer_id):
    tenant = Tenant.objects.filter(stripe_customer_id=customer_id, plan_offered=False).first()
    if tenant is None:
        return
    url = request.build_absolute_uri(reverse("tenants:account"))
    if not send_trial_reminder(tenant, url):
        logger.error("Trial reminder not sent for structure %s.", tenant.pk)
