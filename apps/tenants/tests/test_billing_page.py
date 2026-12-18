"""The "Compte et offre" page and its two Stripe doors, without any real call to Stripe."""

from unittest.mock import MagicMock

import pytest
import stripe
from django.urls import reverse

from apps.accounts.factories import UserFactory
from apps.accounts.models import Membership
from apps.tenants.factories import TenantFactory

pytestmark = pytest.mark.django_db

PRICES = {
    "data": [
        {"lookup_key": k, "id": f"p_{k}"}
        for k in ("pilotage_mensuel", "collectif_annuel", "acces_sup_annuel", "acces_sup_mensuel")
    ]
}


@pytest.fixture
def api(monkeypatch, settings):
    settings.SUBSCRIPTIONS_ENABLED = True
    settings.STRIPE_SECRET_KEY = "sk_test"
    mock = MagicMock()
    mock.Price.list.side_effect = lambda lookup_keys, **kw: {
        "data": [p for p in PRICES["data"] if p["lookup_key"] in lookup_keys]
    }
    mock.checkout.Session.create.return_value = {"url": "https://stripe.test/pay"}
    mock.billing_portal.Session.create.return_value = {"url": "https://stripe.test/portal"}
    monkeypatch.setattr(stripe, "Price", mock.Price)
    monkeypatch.setattr(stripe.checkout, "Session", mock.checkout.Session)
    monkeypatch.setattr(stripe.billing_portal, "Session", mock.billing_portal.Session)
    return mock


def _login(client, role=Membership.Role.OWNER, **fields):
    tenant = TenantFactory(**fields)
    user = UserFactory()
    Membership.objects.create(user=user, tenant=tenant, role=role)
    client.force_login(user)
    return tenant


def _checkout(client, **data):
    return client.post(reverse("tenants:billing-checkout"), data)


def test_checkout_for_pilotage_uses_the_lookup_key_and_the_structure(client, api):
    tenant = _login(client, plan_offered=True)
    response = _checkout(client, plan="pilotage", period="mensuel", extra="3")
    assert response.url == "https://stripe.test/pay"
    sent = api.checkout.Session.create.call_args.kwargs
    assert sent["line_items"] == [{"price": "p_pilotage_mensuel", "quantity": 1}]  # no option
    assert sent["client_reference_id"] == str(tenant.pk)
    assert sent["subscription_data"] == {"metadata": {"offre": "pilotage"}}
    assert "customer_email" in sent and "customer" not in sent


def test_collectif_takes_the_option_in_the_same_period_and_reuses_the_customer(client, api):
    _login(client, stripe_customer_id="cus_9", plan_offered=False)
    _checkout(client, plan="collectif", period="annuel", extra="2")
    sent = api.checkout.Session.create.call_args.kwargs
    assert sent["line_items"] == [
        {"price": "p_collectif_annuel", "quantity": 1},
        {"price": "p_acces_sup_annuel", "quantity": 2},
    ]
    assert sent["customer"] == "cus_9" and "customer_email" not in sent


@pytest.mark.parametrize(
    "data",
    [
        {"plan": "decouverte", "period": "mensuel"},
        {"plan": "collectif", "period": "annuel", "extra": "21"},
        {"plan": "collectif", "period": "hebdo"},
    ],
)
def test_wrong_choices_are_refused(client, api, data):
    _login(client)
    assert _checkout(client, **data).status_code == 404
    api.checkout.Session.create.assert_not_called()


def test_a_manager_and_a_visitor_are_refused(client, api):
    _login(client, role=Membership.Role.MEMBER)
    assert _checkout(client, plan="pilotage", period="mensuel").status_code == 403
    assert client.post(reverse("tenants:billing-portal")).status_code == 403
    client.logout()
    assert client.post(reverse("tenants:billing-portal")).status_code == 302
    api.billing_portal.Session.create.assert_not_called()


def test_the_portal_is_always_the_one_of_the_current_structure(client, api):
    TenantFactory(stripe_customer_id="cus_other", plan_offered=False)
    _login(client, stripe_customer_id="cus_mine", plan_offered=False)
    assert client.post(reverse("tenants:billing-portal")).url == "https://stripe.test/portal"
    assert api.billing_portal.Session.create.call_args.kwargs["customer"] == "cus_mine"


def test_no_portal_without_a_stripe_customer_or_for_an_offered_structure(client, api):
    _login(client, plan_offered=False)
    assert client.post(reverse("tenants:billing-portal")).status_code == 404


def test_a_subscriber_cannot_start_a_second_checkout(client, api):
    _login(client, plan="pilotage", plan_offered=False, subscription_status="active")
    assert _checkout(client, plan="collectif", period="annuel").status_code == 404


def test_stripe_down_gives_a_message_not_an_error(client, api):
    _login(client)
    api.Price.list.side_effect = stripe.APIConnectionError("down")
    response = _checkout(client, plan="pilotage", period="mensuel")
    assert response.url == reverse("tenants:account")


def test_with_subscriptions_off_nothing_is_offered_and_stripe_is_not_called(client, api, settings):
    settings.SUBSCRIPTIONS_ENABLED = False
    _login(client)
    assert _checkout(client, plan="pilotage", period="mensuel").status_code == 404
    page = client.get(reverse("tenants:account")).content.decode()
    assert "Choisir une formule" not in page
    assert api.mock_calls == []


def test_the_page_shows_the_free_year_and_the_choice(client, api):
    from datetime import date

    _login(
        client,
        plan="decouverte",
        plan_offered=False,
        subscription_status="trialing",
        stripe_customer_id="cus_1",
        trial_ends_on=date(2027, 12, 1),
    )
    page = client.get(reverse("tenants:account")).content.decode()
    assert "Votre année gratuite se termine le 01/12/2027" in page
    assert page.count("btn-primary") == 1
    assert "Choisir une formule" in page and "Gérer mon abonnement" in page


def _account(client, **fields):
    _login(client, **fields)
    return client.get(reverse("tenants:account")).content.decode()


@pytest.mark.parametrize(
    ("fields", "text", "primary"),
    [
        (
            {"plan": "decouverte", "plan_offered": False, "trial_ends_on": "2027-03-01"},
            "Votre année gratuite se termine le 01/03/2027",
            1,
        ),
        (
            {
                "plan": "pilotage",
                "plan_offered": False,
                "stripe_customer_id": "cus_1",
                "subscription_status": "active",
                "current_period_ends_on": "2027-01-15",
            },
            "Prochaine échéance le 15/01/2027",
            1,
        ),
        (
            {"plan": "decouverte", "plan_offered": False, "subscription_status": "canceled"},
            "Votre abonnement est terminé. Vos données sont conservées",
            1,
        ),
        ({"plan_offered": True}, "Formule offerte : aucun paiement.", 0),
    ],
)
def test_each_state_has_its_text_and_at_most_one_coral_button(client, api, fields, text, primary):
    html = _account(client, **fields)
    assert text in html
    assert html.count("btn-primary") == primary


def test_usage_is_shown_as_text_and_a_gauge(client, api):
    html = _account(client, plan="decouverte", plan_offered=False)
    assert "0 / 10" in html and "width: 0%" in html
    assert "Votre formule" in html
