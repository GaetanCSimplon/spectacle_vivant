"""The formulas of Paratge, checked against the reference set of spec 03 §4.3."""

from decimal import Decimal as D

import pytest

from apps.finance.services import Verdict, paratge

BASE = {
    "price": D("2500"),
    "artists": 4,
    "fee": D("250"),
    "charge_rate": D("0.45"),
    "technical": D("300"),
    "travel": D("450"),
    "admin": D("0"),
    "other": D("100"),
    "creation": D("6000"),
    "creation_funding": D("0"),
    "touring_funding": D("0"),
    "carry_surplus": False,
    "planned_dates": 12,
    "commission_rate": D("0.10"),
    "contingency_rate": D("0.05"),
    "safety_rate": D("0.10"),
}


def run(**changes):
    return paratge(**{**BASE, **changes})


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        # A funding only "asked for" is not passed to the function (it takes acquired money only).
        ({}, "500.00 0.00 -675.00 3294.12 3733.33 133.62"),
        ({"creation_funding": D("2000")}, "333.33 0.00 -508.33 3098.04 3511.11 162.36"),
        ({"touring_funding": D("1200")}, "500.00 100.00 -575.00 3176.47 3600.00 150.86"),
        (
            {"creation_funding": D("8000"), "carry_surplus": True},
            "0.00 166.67 -8.33 2509.80 2844.44 248.56",
        ),
        ({"creation_funding": D("8000")}, "0.00 0.00 -175.00 2705.88 3066.67 219.83"),
    ],
)
def test_reference_set(changes, expected):
    result = run(**changes)
    amounts = (
        result.amortisation,
        result.support,
        result.balance,
        result.floor_price,
        result.advised_price,
        result.max_fee,
    )

    assert amounts == tuple(D(value) for value in expected.split())
    assert result.verdict == Verdict.LOSS


@pytest.mark.parametrize(
    ("price", "verdict"),
    [
        ("3294.11", Verdict.LOSS),
        ("3294.12", Verdict.TIGHT),
        ("3733.32", Verdict.TIGHT),
        ("3733.33", Verdict.HEALTHY),  # equal to the advised price as displayed
    ],
)
def test_verdict_thresholds(price, verdict):
    assert run(price=D(price)).verdict == verdict


def test_no_floor_nor_advised_price_when_nothing_is_left_of_the_price():
    result = run(commission_rate=D("0.95"))

    assert result.floor_price is None
    assert result.advised_price is None


def test_only_the_advised_price_is_missing_when_the_safety_rate_takes_the_rest():
    result = run(price=D("100000"), safety_rate=D("0.90"))

    assert result.floor_price is not None
    assert result.advised_price is None
    assert result.verdict == Verdict.TIGHT


def test_dates_needed_to_amortise_the_creation():
    assert run().dates_to_amortise is None  # never at this price
    assert run(price=D("3000")).dates_to_amortise == 24  # 6000 / 250
    assert run(creation=D("0")).dates_to_amortise == 0


def test_no_planned_date_counts_as_one():
    assert run(planned_dates=0).amortisation == D("6000.00")


def test_no_artist_means_no_maximum_fee():
    assert run(artists=0).max_fee is None


def test_the_maximum_fee_is_never_negative():
    assert run(price=D("0")).max_fee == D("0.00")
