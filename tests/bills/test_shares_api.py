"""Tests for the Bills shares API."""

import datetime
from decimal import Decimal

from splitpay.bills import storage as bills_storage
from splitpay.bills.schemas import NewBill
from splitpay.members import storage as members_storage
from splitpay.members.schemas import NewMember


def test_bill_shares_endpoint(client, session):
    """A bill's prorated shares are returned through the API."""
    ana = members_storage.add_member(
        session,
        NewMember(name="Ana", move_in=datetime.date(2026, 1, 1)),
    )
    ben = members_storage.add_member(
        session,
        NewMember(name="Ben", move_in=datetime.date(2026, 1, 21)),
    )

    bill = bills_storage.add_bill(
        session,
        NewBill(
            category="electricity",
            description="January electricity",
            amount=Decimal("42.00"),
            period_start=datetime.date(2026, 1, 1),
            period_end=datetime.date(2026, 1, 31),
            paid_by_id=ana.id,
        ),
    )

    response = client.get(f"/api/bills/{bill.id}/shares")

    assert response.status_code == 200

    result = {row["member_id"]: Decimal(str(row["amount"])) for row in response.json()}

    assert result == {
        ana.id: Decimal("31.00"),
        ben.id: Decimal("11.00"),
    }
    assert sum(result.values()) == Decimal("42.00")


def test_shares_for_missing_bill(client):
    """Requesting shares for a nonexistent bill returns 404."""
    response = client.get("/api/bills/9999/shares")

    assert response.status_code == 404
