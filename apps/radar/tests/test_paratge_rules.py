from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts.models import Membership
from apps.catalog.factories import ShowFundingFactory
from apps.catalog.models import Show, ShowFunding
from apps.documents.services import generate_contract_pdf
from apps.gigs.factories import GigFactory, GigMemberFactory
from apps.gigs.models import Gig
from apps.radar import rules
from apps.tenants.factories import MembershipFactory, PersonFactory

pytestmark = pytest.mark.django_db

ECONOMIC = {"RAD-30", "RAD-31", "RAD-33", "RAD-37"}
# One artist at 100 € with 45 % of charges: 145 € of costs, floor 152.63 €, advised 170.59 €.
MODEL = {"show__artists_count": 1, "show__artist_fee": Decimal("100")}


def make_gig(price="100.00", **kwargs):
    return GigFactory(price=Decimal(price), **MODEL | kwargs)


def codes(gig, owner=True):
    return {f.code for f in rules.for_gig(gig, owner=owner)} & ECONOMIC


@pytest.mark.parametrize(
    ("price", "expected"),
    [("100.00", {"RAD-30"}), ("160.00", {"RAD-31"}), ("500.00", set())],
)
def test_the_verdict_of_paratge_becomes_a_finding(price, expected):
    assert codes(make_gig(price)) == expected


def test_a_loss_is_to_fix_marked_estimation_and_leads_to_paratge():
    gig = make_gig()

    finding = next(f for f in rules.for_gig(gig, owner=True) if f.code == "RAD-30")

    assert finding.severity == rules.FIX
    assert "-50,00 € (estimation)" in finding.message  # French decimals
    assert finding.fix_url.endswith("#paratge")
    assert finding.action_label == "Voir ce qui débloque"


def test_missing_data_gives_rad_33_and_no_verdict():
    assert codes(make_gig(show__artist_fee=None)) == {"RAD-33"}


def test_incomplete_team_fees_give_rad_33_with_the_verdict_of_the_model():
    gig = make_gig()
    for amount in (Decimal("90"), None):
        GigMemberFactory(gig=gig, person=PersonFactory(tenant=gig.tenant), cachet_amount=amount)

    assert codes(gig) == {"RAD-33", "RAD-30"}


@pytest.mark.parametrize(
    "kwargs",
    [{"status": Gig.Status.CANCELLED}, {"is_free": True}, {"price": "0.00"}],
)
def test_no_economic_finding_without_a_price_to_judge(kwargs):
    assert codes(make_gig(**kwargs)) == set()


def surplus_show(choice=Show.SurplusChoice.LATER, amount="800"):
    gig = make_gig("500.00", show__creation_cost=Decimal("500"), show__planned_dates=10)
    gig.show.surplus_choice = choice
    gig.show.save()
    ShowFundingFactory(
        tenant=gig.tenant,
        show=gig.show,
        amount=Decimal(amount),
        status=ShowFunding.Status.ACQUIRED,
        allocation=ShowFunding.Allocation.CREATION,
    )
    return gig


def test_an_undecided_surplus_is_reported_once_on_the_show():
    gig = surplus_show()

    found = [f for f in rules.all_findings(gig.tenant, owner=True) if f.code == "RAD-37"]

    assert len(found) == 1
    assert "300" in found[0].message
    assert found[0].fix_url.endswith("#model-card")


@pytest.mark.parametrize(
    "kwargs", [{"choice": Show.SurplusChoice.KEEP}, {"amount": "500"}], ids=["decided", "none"]
)
def test_no_rad_37_once_decided_or_without_surplus(kwargs):
    gig = surplus_show(**kwargs)

    assert "RAD-37" not in {f.code for f in rules.all_findings(gig.tenant, owner=True)}


def test_signing_warns_the_owner_of_a_loss():
    gig = make_gig()

    assert "RAD-30" in {f.code for f in rules.for_action("contract_sign", gig, owner=True)}
    assert "RAD-30" not in {f.code for f in rules.for_action("contract_sign", gig)}


@pytest.mark.parametrize(
    ("role", "sees"), [(Membership.Role.OWNER, True), (Membership.Role.MEMBER, False)]
)
def test_only_the_owner_reads_the_economic_findings_on_every_screen(client, role, sees):
    membership = MembershipFactory(role=role)
    client.force_login(membership.user)
    # Nothing else to report on this date: its list line shows the first alert only.
    gig = make_gig(tenant=membership.tenant, venue__city="Sète", promoter__siret="12345678901234")
    generate_contract_pdf(gig)
    urls = [
        reverse("radar:radar"),
        reverse("radar:panel"),
        reverse("radar:panel") + f"?gig={gig.pk}",
        reverse("gigs:detail", args=[gig.pk]),
        reverse("gigs:list"),
    ]
    if sees:  # signing is owner only (403 for a manager)
        urls.append(reverse("documents:contract-sign", args=[gig.pk]))

    for url in urls:
        response = client.get(url)
        content = response.content.decode()

        assert response.status_code == 200, url
        assert ("à perte" in content.lower()) is sees, url


def test_another_structure_sees_no_economic_finding(client):
    make_gig(promoter__name="Mairie secrète")
    client.force_login(MembershipFactory().user)

    content = client.get(reverse("radar:radar")).content.decode()

    assert "Mairie secrète" not in content
