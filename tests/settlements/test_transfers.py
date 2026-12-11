"""Tests of the minimum transfers: only maths, no database.

Members in the examples: 1 = Ana, 2 = Ben, 3 = Caro, 4 = Dani.
"""

from decimal import Decimal

import pytest

from splitpay.settlements.transfers import Transfer, minimum_transfers


def test_three_members():
    balances = {1: Decimal("30.00"), 2: Decimal("-10.00"), 3: Decimal("-20.00")}

    assert minimum_transfers(balances) == [
        Transfer(from_member_id=3, to_member_id=1, amount=Decimal("20.00")),
        Transfer(from_member_id=2, to_member_id=1, amount=Decimal("10.00")),
    ]


def test_four_members_need_three_transfers():
    balances = {
        1: Decimal("50.00"),
        2: Decimal("10.00"),
        3: Decimal("-25.00"),
        4: Decimal("-35.00"),
    }

    assert minimum_transfers(balances) == [
        Transfer(from_member_id=4, to_member_id=1, amount=Decimal("35.00")),
        Transfer(from_member_id=3, to_member_id=1, amount=Decimal("15.00")),
        Transfer(from_member_id=3, to_member_id=2, amount=Decimal("10.00")),
    ]


def test_with_equal_debts_the_lowest_id_pays_first():
    # Caro (3) and Dani (4) owe the same: Caro goes first.
    balances = {1: Decimal("50.00"), 3: Decimal("-25.00"), 4: Decimal("-25.00")}

    assert minimum_transfers(balances) == [
        Transfer(from_member_id=3, to_member_id=1, amount=Decimal("25.00")),
        Transfer(from_member_id=4, to_member_id=1, amount=Decimal("25.00")),
    ]


def test_nobody_pays_when_everybody_is_even():
    balances = {1: Decimal("0.00"), 2: Decimal("0.00")}

    assert minimum_transfers(balances) == []


def test_cents_are_never_lost():
    # 10.00 split by 3 (3.34 + 3.33 + 3.33), paid by Ana.
    balances = {1: Decimal("6.66"), 2: Decimal("-3.33"), 3: Decimal("-3.33")}

    transfers = minimum_transfers(balances)

    assert len(transfers) == 2  # at most n - 1
    assert sum(t.amount for t in transfers) == Decimal("6.66")


def test_balances_that_do_not_add_up_to_0_are_an_error():
    balances = {1: Decimal("10.00"), 2: Decimal("-9.99")}

    with pytest.raises(ValueError):
        minimum_transfers(balances)
