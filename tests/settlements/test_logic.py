"""Tests for the settle-up calculations that don't use the database."""

from datetime import date
from decimal import Decimal

import pytest

from splitpay.members.models import Member
from splitpay.settlements.models import Settlement
from splitpay.settlements.storage import (
    days_overdue,
    lived_there_on,
    minimum_transfers,
    split_equally,
)


def euros(text):
    return Decimal(text)


# split_equally ---------------------------------------------------------------


def test_split_exactly():
    assert split_equally(euros("30.00"), [1, 2, 3]) == {
        1: euros("10.00"),
        2: euros("10.00"),
        3: euros("10.00"),
    }


def test_split_with_cents_left_over_loses_nothing():
    parts = split_equally(euros("10.00"), [3, 1, 2])
    assert parts == {1: euros("3.34"), 2: euros("3.33"), 3: euros("3.33")}
    assert sum(parts.values()) == euros("10.00")


def test_split_between_nobody_is_an_error():
    with pytest.raises(ValueError):
        split_equally(euros("10.00"), [])


# lived_there_on --------------------------------------------------------------


def test_lived_there_on():
    member = Member(name="Ana", move_in=date(2026, 11, 10), move_out=date(2026, 11, 20))
    assert not lived_there_on(member, date(2026, 11, 9))
    assert lived_there_on(member, date(2026, 11, 10))  # move-in day counts
    assert lived_there_on(member, date(2026, 11, 20))  # move-out day counts
    assert not lived_there_on(member, date(2026, 11, 21))


def test_still_lives_there():
    member = Member(name="Ana", move_in=date(2026, 1, 1), move_out=None)
    assert lived_there_on(member, date(2030, 1, 1))


# minimum_transfers -----------------------------------------------------------


def test_nothing_to_settle():
    assert minimum_transfers({1: euros("0.00"), 2: euros("0.00")}) == []


def test_one_debtor_one_creditor():
    [transfer] = minimum_transfers({1: euros("25.00"), 2: euros("-25.00")})
    assert (transfer.from_member_id, transfer.to_member_id) == (2, 1)
    assert transfer.amount == euros("25.00")


def test_chain_of_debts_becomes_fewer_transfers():
    # 3 owes 2 10 €, and 2 owes 1 10 €: member 2 is even, so 3 pays 1 directly.
    transfers = minimum_transfers(
        {1: euros("10.00"), 2: euros("0.00"), 3: euros("-10.00")}
    )
    assert [(t.from_member_id, t.to_member_id, t.amount) for t in transfers] == [
        (3, 1, euros("10.00"))
    ]


def test_never_more_than_n_minus_one_transfers():
    balances = {
        1: euros("40.00"),
        2: euros("-15.00"),
        3: euros("-15.00"),
        4: euros("-10.00"),
        5: euros("0.00"),
    }
    transfers = minimum_transfers(balances)
    assert len(transfers) <= len(balances) - 1

    # After the transfers, everyone is even.
    for t in transfers:
        balances[t.from_member_id] += t.amount
        balances[t.to_member_id] -= t.amount
    assert all(balance == 0 for balance in balances.values())


def test_balances_that_do_not_add_up_to_zero_are_an_error():
    with pytest.raises(ValueError):
        minimum_transfers({1: euros("10.00"), 2: euros("-5.00")})


# days_overdue ----------------------------------------------------------------


def settlement(due, paid_on=None):
    return Settlement(
        from_member_id=1,
        to_member_id=2,
        amount=euros("5.00"),
        due_date=due,
        paid_on=paid_on,
    )


@pytest.mark.parametrize(
    ("today", "days"),
    [(date(2026, 11, 30), 0), (date(2026, 12, 1), 0), (date(2026, 12, 4), 3)],
)
def test_days_overdue(today, days):
    assert days_overdue(settlement(date(2026, 12, 1)), today) == days


def test_a_paid_settlement_is_never_overdue():
    paid = settlement(date(2026, 12, 1), paid_on=date(2026, 12, 20))
    assert days_overdue(paid, date(2027, 1, 1)) == 0
