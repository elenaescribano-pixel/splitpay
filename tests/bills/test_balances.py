"""Tests for household bills in settlement balances."""

import datetime
from decimal import Decimal

from splitpay.bills import storage as bills_storage
from splitpay.bills.schemas import NewBill
from splitpay.members import storage as members_storage
from splitpay.members.schemas import NewMember
from splitpay.settlements import storage as settlements_storage


def test_bill_affects_settlement_balances(session):
    """The bill payer is credited and both members owe their shares."""
    ana = members_storage.add_member(
        session,
        NewMember(name="Ana", move_in=datetime.date(2026, 1, 1)),
    )
    ben = members_storage.add_member(
        session,
        NewMember(name="Ben", move_in=datetime.date(2026, 1, 1)),
    )

    bills_storage.add_bill(
        session,
        NewBill(
            category="electricity",
            description="January electricity",
            amount=Decimal("100.00"),
            period_start=datetime.date(2026, 1, 1),
            period_end=datetime.date(2026, 1, 31),
            paid_by_id=ana.id,
        ),
    )

    result = settlements_storage.balances(session)

    assert result[ana.id] == Decimal("50.00")
    assert result[ben.id] == Decimal("-50.00")
    assert sum(result.values()) == Decimal("0.00")
