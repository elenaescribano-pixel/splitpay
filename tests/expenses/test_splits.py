"""Tests for the split calculation (splits.py): only maths, no database."""

from datetime import date
from decimal import Decimal

import pytest

from splitpay.expenses.splits import (
    lived_there_on,
    split_by_item,
    split_by_percent,
    split_equally,
)
from splitpay.members.models import Member

# A member who lived in the flat from 1 to 30 November, both days included.
# We don't save it in a database: lived_there_on only reads its dates.
NOVEMBER_ONLY = Member(
    name="Mads", move_in=date(2026, 11, 1), move_out=date(2026, 11, 30)
)

# A member who moved in on 1 September and still lives there.
STILL_THERE = Member(name="Lorena", move_in=date(2026, 9, 1), move_out=None)


# --- lived_there_on ---------------------------------------------------------


def test_lived_there_in_the_middle():
    assert lived_there_on(NOVEMBER_ONLY, date(2026, 11, 15))


def test_the_move_in_day_counts():
    assert lived_there_on(NOVEMBER_ONLY, date(2026, 11, 1))


def test_the_move_out_day_counts():
    assert lived_there_on(NOVEMBER_ONLY, date(2026, 11, 30))


def test_before_moving_in():
    assert not lived_there_on(NOVEMBER_ONLY, date(2026, 10, 31))


def test_after_moving_out():
    assert not lived_there_on(NOVEMBER_ONLY, date(2026, 12, 1))


def test_still_lives_there():
    assert lived_there_on(STILL_THERE, date(2027, 6, 1))


# --- split_equally ----------------------------------------------------------


def test_split_that_is_exact():
    assert split_equally(Decimal("30.00"), [1, 2, 3]) == {
        1: Decimal("10.00"),
        2: Decimal("10.00"),
        3: Decimal("10.00"),
    }


def test_the_cent_left_over_goes_to_the_first_member():
    # 10.00 / 3 = 3.333...: one member pays 3.34 and the other two 3.33.
    assert split_equally(Decimal("10.00"), [1, 2, 3]) == {
        1: Decimal("3.34"),
        2: Decimal("3.33"),
        3: Decimal("3.33"),
    }


def test_two_cents_left_over():
    # 0.05 / 3: 5 cents = 1 each, and 2 left over for the first two members.
    assert split_equally(Decimal("0.05"), [1, 2, 3]) == {
        1: Decimal("0.02"),
        2: Decimal("0.02"),
        3: Decimal("0.01"),
    }


def test_the_shares_always_add_up_to_the_amount():
    for amount in ["10.00", "0.01", "99.99", "100.00", "7.31"]:
        shares = split_equally(Decimal(amount), [1, 2, 3, 4, 5, 6, 7])
        assert sum(shares.values()) == Decimal(amount)


def test_only_one_member_pays_everything():
    assert split_equally(Decimal("12.50"), [4]) == {4: Decimal("12.50")}


def test_amounts_always_have_two_decimals():
    # 3.00 and not 3: the API shows money with two decimals.
    shares = split_equally(Decimal("6.00"), [1, 2])
    assert str(shares[1]) == "3.00"


def test_no_members_is_an_error():
    # Felipe's suggestion in #20: with an empty list, divmod would divide by 0.
    # pytest.raises checks that the code inside raises that error.
    with pytest.raises(ValueError):
        split_equally(Decimal("10.00"), [])


# --- split_by_percent -------------------------------------------------------


def test_split_by_percent_that_is_exact():
    # 50%, 25% and 25% of 10.00.
    percents = {1: Decimal("50"), 2: Decimal("25"), 3: Decimal("25")}
    assert split_by_percent(Decimal("10.00"), percents) == {
        1: Decimal("5.00"),
        2: Decimal("2.50"),
        3: Decimal("2.50"),
    }


def test_split_by_percent_gives_the_cent_left_over_to_the_first_member():
    # 33.33% of 10.00 is 3.333, so each one gets 3.33 and 1 cent is left over.
    percents = {1: Decimal("33.33"), 2: Decimal("33.33"), 3: Decimal("33.34")}
    assert split_by_percent(Decimal("10.00"), percents) == {
        1: Decimal("3.34"),
        2: Decimal("3.33"),
        3: Decimal("3.33"),
    }


def test_split_by_percent_always_adds_up_to_the_amount():
    percents = {1: Decimal("12.5"), 2: Decimal("37.5"), 3: Decimal("50")}
    for amount in ["10.00", "0.01", "99.99", "7.31"]:
        shares = split_by_percent(Decimal(amount), percents)
        assert sum(shares.values()) == Decimal(amount)


def test_split_by_percent_with_no_percentages_is_an_error():
    with pytest.raises(ValueError):
        split_by_percent(Decimal("10.00"), {})


# --- split_by_item ----------------------------------------------------------


def test_split_by_item():
    # Bread 6.00 for the three of them, and wine 24.00 only for 1 and 2.
    items = [(Decimal("6.00"), [1, 2, 3]), (Decimal("24.00"), [1, 2])]
    assert split_by_item(items) == {
        1: Decimal("14.00"),  # 2.00 of bread + 12.00 of wine
        2: Decimal("14.00"),
        3: Decimal("2.00"),  # only the bread
    }


def test_split_by_item_gives_each_cent_left_over_inside_its_item():
    # 10.00 between 3 gives 3.34 + 3.33 + 3.33, and 1.00 for member 3 alone.
    items = [(Decimal("10.00"), [1, 2, 3]), (Decimal("1.00"), [3])]
    assert split_by_item(items) == {
        1: Decimal("3.34"),
        2: Decimal("3.33"),
        3: Decimal("4.33"),
    }


def test_split_by_item_always_adds_up_to_the_prices():
    items = [(Decimal("7.31"), [1, 2, 3]), (Decimal("0.05"), [2, 4])]
    assert sum(split_by_item(items).values()) == Decimal("7.36")


def test_split_by_item_with_no_items_is_an_error():
    with pytest.raises(ValueError):
        split_by_item([])


def test_an_item_with_nobody_is_an_error():
    with pytest.raises(ValueError):
        split_by_item([(Decimal("5.00"), [])])
