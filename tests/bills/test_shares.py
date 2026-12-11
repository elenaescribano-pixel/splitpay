"""Tests for prorated household bill shares."""

import datetime
from decimal import Decimal

from splitpay.bills import storage as bills_storage
from splitpay.bills.schemas import NewBill
from splitpay.members import storage as members_storage
from splitpay.members.schemas import NewMember


def add_member(session, name, move_in, move_out=None):
    """Create a member for testing."""
    return members_storage.add_member(
        session,
        NewMember(
            name=name,
            move_in=move_in,
            move_out=move_out,
        ),
    )


def add_bill(session, amount, payer_id, start, end):
    """Create a household bill for testing."""
    return bills_storage.add_bill(
        session,
        NewBill(
            category="electricity",
            description="Test electricity bill",
            amount=Decimal(amount),
            period_start=start,
            period_end=end,
            paid_by_id=payer_id,
        ),
    )


def test_equal_shares_for_full_month(session):
    """Two members living together should split the bill equally."""
    first = add_member(session, "Ana", datetime.date(2026, 1, 1))
    second = add_member(session, "Ben", datetime.date(2026, 1, 1))

    add_bill(
        session,
        "100.00",
        first.id,
        datetime.date(2026, 1, 1),
        datetime.date(2026, 1, 31),
    )

    result = bills_storage.shares(session)

    assert result[first.id] == Decimal("50.00")
    assert result[second.id] == Decimal("50.00")
    assert sum(result.values()) == Decimal("100.00")


def test_shares_prorated_by_days(session):
    """Members pay proportionally to their days during the billing period."""
    ana = add_member(session, "Ana", datetime.date(2026, 1, 1))
    ben = add_member(session, "Ben", datetime.date(2026, 1, 21))

    bill = add_bill(
        session,
        "42.00",
        ana.id,
        datetime.date(2026, 1, 1),
        datetime.date(2026, 1, 31),
    )

    result = bills_storage.bill_shares(session, bill)

    # Ana: 31 days; Ben: 11 days. Total weighted days: 42.
    assert result[ana.id] == Decimal("31.00")
    assert result[ben.id] == Decimal("11.00")
    assert sum(result.values()) == Decimal("42.00")


def test_rounding_adds_up_to_exact_cent(session):
    """Rounding must not create or lose any money."""
    first = add_member(session, "Ana", datetime.date(2026, 1, 1))
    second = add_member(session, "Ben", datetime.date(2026, 1, 1))
    third = add_member(session, "Carla", datetime.date(2026, 1, 1))

    bill = add_bill(
        session,
        "100.00",
        first.id,
        datetime.date(2026, 1, 1),
        datetime.date(2026, 1, 31),
    )

    result = bills_storage.bill_shares(session, bill)

    assert result[first.id] == Decimal("33.34")
    assert result[second.id] == Decimal("33.33")
    assert result[third.id] == Decimal("33.33")
    assert sum(result.values()) == bill.amount


def test_shares_add_across_multiple_bills(session):
    """Shares from multiple bills must be accumulated correctly."""
    ana = add_member(session, "Ana", datetime.date(2026, 1, 1))
    ben = add_member(session, "Ben", datetime.date(2026, 1, 1))

    add_bill(
        session,
        "60.00",
        ana.id,
        datetime.date(2026, 1, 1),
        datetime.date(2026, 1, 31),
    )

    add_bill(
        session,
        "40.00",
        ben.id,
        datetime.date(2026, 2, 1),
        datetime.date(2026, 2, 28),
    )

    result = bills_storage.shares(session)

    assert result[ana.id] == Decimal("50.00")
    assert result[ben.id] == Decimal("50.00")
    assert sum(result.values()) == Decimal("100.00")
