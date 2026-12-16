from datetime import date, timedelta

import pytest
import stripe
from django.utils import timezone

from apps.gigs.factories import GigFactory
from apps.gigs.models import Gig
from apps.tenants.billing import sync_subscription
from apps.tenants.factories import TenantFactory
from apps.tenants.models import Tenant
from apps.tenants.plans import usage

pytestmark = pytest.mark.django_db
Plan = Tenant.Plan
END = 1830000000  # 2027-12-28


def _subscription(*prices, status="active", offre="", sub_id="sub_1", quantity=1):
    items = [
        {"price": {"lookup_key": key}, "quantity": quantity, "current_period_end": END}
        for key in prices
    ]
    return {
        "id": sub_id,
        "customer": "cus_1",
        "status": status,
        "trial_end": END if status == "trialing" else None,
        "metadata": {"offre": offre} if offre else {},
        "items": {"data": items},
    }


def _subscriber(**fields):
    return TenantFactory(plan_offered=False, **fields)


@pytest.mark.parametrize(
    ("subscription", "plan", "extra"),
    [
        (
            _subscription("pilotage_mensuel", status="trialing", offre="decouverte"),
            "decouverte",
            0,
        ),
        (
            _subscription("collectif_annuel", status="trialing", offre="decouverte"),
            "collectif",
            0,
        ),
        (_subscription("pilotage_mensuel", offre="decouverte"), "pilotage", 0),
        (_subscription("pilotage_annuel", status="past_due"), "pilotage", 0),
        (_subscription("collectif_mensuel"), "collectif", 0),
        (_subscription("collectif_mensuel", "acces_sup_mensuel", quantity=3), "collectif", 3),
        (_subscription("pilotage_mensuel", "acces_sup_mensuel"), "pilotage", 0),
    ],
)
def test_a_subscription_gives_its_plan_and_accesses(subscription, plan, extra):
    tenant = _subscriber()
    sync_subscription(tenant, subscription)
    sync_subscription(tenant, subscription)  # idempotent
    tenant.refresh_from_db()
    assert (tenant.plan, tenant.extra_artist_accesses) == (plan, extra)
    assert tenant.stripe_subscription_id == "sub_1"
    assert tenant.current_period_ends_on == date(2027, 12, 28)


def test_a_real_stripe_object_is_read_like_the_examples():
    tenant = _subscriber()
    data = _subscription("pilotage_mensuel", status="trialing", offre="decouverte")
    sync_subscription(tenant, stripe.Subscription.construct_from(data, "sk_test"))
    assert tenant.plan == Plan.DECOUVERTE
    assert tenant.trial_ends_on == date(2027, 12, 28)


@pytest.mark.parametrize("status", ["canceled", "unpaid", "paused"])
def test_a_stopped_subscription_is_recorded_and_keeps_the_plan(status):
    tenant = _subscriber(plan=Plan.PILOTAGE, stripe_subscription_id="sub_1")
    sync_subscription(tenant, _subscription("pilotage_mensuel", status=status))
    tenant.refresh_from_db()
    assert (tenant.plan, tenant.subscription_status) == ("pilotage", status)


@pytest.mark.parametrize(
    "subscription",
    [
        _subscription("collectif_mensuel", status="incomplete"),
        _subscription("unknown_price"),
        _subscription("pilotage_mensuel", status="canceled", sub_id="sub_old"),
    ],
)
def test_what_must_not_change_anything(subscription):
    tenant = _subscriber(
        plan=Plan.PILOTAGE, stripe_subscription_id="sub_1", subscription_status="active"
    )
    sync_subscription(tenant, subscription)
    tenant.refresh_from_db()
    assert (tenant.plan, tenant.subscription_status) == ("pilotage", "active")
    assert tenant.stripe_subscription_id == "sub_1"


def test_a_structure_is_offered_by_default_and_stripe_never_changes_it():
    tenant = TenantFactory(extra_artist_accesses=2)
    assert tenant.plan_offered
    sync_subscription(tenant, _subscription("pilotage_mensuel", status="canceled"))
    tenant.refresh_from_db()
    assert (tenant.plan, tenant.extra_artist_accesses) == ("collectif", 2)
    assert tenant.stripe_subscription_id == ""


def test_only_coming_dates_that_are_not_cancelled_are_active():
    tenant = TenantFactory()
    today = timezone.localdate()
    GigFactory(tenant=tenant, date=today)
    GigFactory(tenant=tenant, date=today - timedelta(days=1))
    GigFactory(tenant=tenant, date=today + timedelta(days=5), status=Gig.Status.CANCELLED)
    assert usage(tenant)["gigs"] == 1
