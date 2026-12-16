from decimal import Decimal

import pytest
from django.urls import reverse

from apps.gigs.factories import GigMemberFactory
from apps.gigs.models import Gig
from apps.tenants.factories import MembershipFactory

from .. import bord, services
from ..factories import ExpenseFactory
from ..models import Expense
from .helpers import make_gig

pytestmark = pytest.mark.django_db

D = Decimal


def test_fees_are_added_to_what_was_spent_to_the_cent():
    gig = make_gig()
    ExpenseFactory(gig=gig, amount="50.10")
    GigMemberFactory(gig=gig, cachet_amount="120.55")
    GigMemberFactory(gig=gig, cachet_amount="80.00")
    GigMemberFactory(gig=gig, cachet_amount=None)

    balance = services.gig_balance(gig)

    assert balance.fees == D("290.80")  # 174.80 + 116.00, charges included
    assert balance.entered == D("50.10")
    assert balance.spent == D("340.90")
    assert balance.result == D("-340.90")
    assert balance.fees_estimated


def test_a_gig_without_team_has_no_fees():
    balance = services.gig_balance(make_gig())

    assert balance.fees == 0
    assert balance.spent == 0


def test_a_cancelled_gig_has_no_fees():
    gig = make_gig(gig_fields={"status": "cancelled"})
    GigMemberFactory(gig=gig, cachet_amount="100.00")

    assert services.gig_balance(gig).fees == 0


def test_other_tenants_members_are_not_counted():
    gig = make_gig()
    GigMemberFactory(cachet_amount="999.00")  # another tenant's gig

    assert services.gig_balance(gig).fees == 0


def test_the_pages_show_the_cost_of_the_team(client):
    gig = make_gig()
    client.force_login(MembershipFactory(tenant=gig.tenant).user)
    GigMemberFactory(gig=gig, cachet_amount="100.00")
    ExpenseFactory(gig=gig, category=Expense.Category.FEES, amount="30.00")

    for url in (reverse("gigs:detail", args=[gig.pk]), reverse("finance:page", args=[gig.pk])):
        text = client.get(url).content.decode()
        assert "Cachets et charges (depuis Social) · estimation" in text
        assert "145,00" in text
        assert "dont dépenses saisies" in text
        assert "comptés deux fois" not in text


def test_another_tenant_gets_404_on_the_pages(client):
    gig = make_gig()
    client.force_login(MembershipFactory().user)

    for url in (reverse("gigs:detail", args=[gig.pk]), reverse("finance:page", args=[gig.pk])):
        assert client.get(url).status_code == 404


def test_a_plain_member_never_sees_the_fees(client):
    gig = make_gig()
    client.force_login(MembershipFactory(tenant=gig.tenant, role="member").user)
    GigMemberFactory(gig=gig, cachet_amount="777.00")

    for url in (reverse("gigs:detail", args=[gig.pk]), reverse("finance:page", args=[gig.pk])):
        text = client.get(url).content.decode()
        assert "777" not in text
        assert "Cachets et charges" not in text
        assert "Coût employeur" not in text
        assert "145" not in text


def test_remaining_planned_and_real_come_from_the_same_two_functions():
    gig = make_gig(price="1000.00")
    ExpenseFactory(gig=gig, amount="50.10")

    balance = services.gig_balance(gig)

    assert balance.remaining_planned == services.remaining_planned(D("1000.00"), D("50.10"))
    assert balance.remaining_planned == D("949.90")  # price excl. tax, not incl. tax
    assert balance.result == services.remaining_real(balance.received, balance.spent)
    assert balance.result == D("-50.10")


def test_employer_cost_is_an_estimation_to_the_cent_and_is_spent():
    gig = make_gig()  # default reference rate: 45 %
    GigMemberFactory(gig=gig, cachet_amount="100.55")

    balance = services.gig_balance(gig)

    assert balance.spent == D("145.80")  # 100.55 x 1.45 = 145.7975
    assert balance.fees_estimated


def test_the_actual_cost_replaces_the_estimation_everywhere():
    gig = make_gig(price="990.00")
    GigMemberFactory(gig=gig, cachet_amount="200.00", actual_employer_cost="301.20")

    balance = services.gig_balance(gig)

    assert (balance.spent, balance.fees_estimated) == (D("301.20"), False)
    assert balance.remaining_planned == D("688.80")
    assert services.team_fees_by_gig(gig.tenant, [gig.pk]) == {gig.pk: D("301.20")}


def test_the_case_of_the_review_gives_one_result_on_the_date_and_the_bord():
    gig = make_gig(price="990.00", gig_fields={"status": Gig.Status.CONFIRMED})
    GigMemberFactory(gig=gig, cachet_amount="200.00")

    balance = services.gig_balance(gig)
    figures = bord.figures_for_gigs(gig.tenant, Gig.objects.all(), with_fees=True)

    assert balance.remaining_planned == figures["remaining_planned"] == D("700.00")


def test_a_plain_member_gets_no_employer_cost():
    gig = make_gig()
    GigMemberFactory(gig=gig, cachet_amount="100.00")

    balance = services.gig_balance(gig, with_fees=False)

    assert balance.fees == 0
    assert not balance.fees_estimated


def test_the_expense_form_no_longer_offers_fees_for_a_new_expense():
    from ..forms import ExpenseForm

    gig = make_gig()
    form = ExpenseForm(tenant=gig.tenant)

    assert Expense.Category.FEES not in [value for value, _ in form.fields["category"].choices]


def test_an_old_fees_expense_stays_editable():
    from ..forms import ExpenseForm

    gig = make_gig()
    old = ExpenseFactory(gig=gig, category=Expense.Category.FEES, amount="100.00")
    GigMemberFactory(gig=gig, cachet_amount="100.00")

    form = ExpenseForm(instance=old, tenant=gig.tenant)

    assert Expense.Category.FEES in [value for value, _ in form.fields["category"].choices]
    old.refresh_from_db()
    assert old.amount == D("100.00")  # kept, never deleted


def test_posting_a_new_fees_expense_is_refused(client):
    gig = make_gig()
    client.force_login(MembershipFactory(tenant=gig.tenant).user)

    client.post(
        reverse("finance:expense-add", args=[gig.pk]),
        {"category": "fees", "label": "Cachet", "amount": "50.00", "date": "2026-11-01"},
    )

    assert not Expense.objects.filter(gig=gig).exists()
