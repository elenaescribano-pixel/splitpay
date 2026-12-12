"""Tests for retrieving, editing and deleting household bills."""

import datetime
from decimal import Decimal

from splitpay.bills import storage as bills_storage
from splitpay.bills.schemas import NewBill
from splitpay.members import storage as members_storage
from splitpay.members.schemas import NewMember


def create_bill(session):
    """Create a member and a bill for testing."""
    member = members_storage.add_member(
        session,
        NewMember(
            name="Ana",
            move_in=datetime.date(2026, 1, 1),
        ),
    )

    bill = bills_storage.add_bill(
        session,
        NewBill(
            category="electricity",
            description="January electricity",
            amount=Decimal("100.00"),
            period_start=datetime.date(2026, 1, 1),
            period_end=datetime.date(2026, 1, 31),
            paid_by_id=member.id,
        ),
    )

    return member, bill


def updated_payload(member_id):
    """Return a valid replacement bill."""
    return {
        "category": "water",
        "description": "Updated water bill",
        "amount": "75.50",
        "period_start": "2026-02-01",
        "period_end": "2026-02-28",
        "paid_by_id": member_id,
    }


def test_get_existing_bill(client, session):
    member, bill = create_bill(session)

    response = client.get(f"/api/bills/{bill.id}")

    assert response.status_code == 200
    assert response.json()["id"] == bill.id
    assert response.json()["paid_by_id"] == member.id


def test_update_bill(client, session):
    member, bill = create_bill(session)

    response = client.put(
        f"/api/bills/{bill.id}",
        json=updated_payload(member.id),
    )

    assert response.status_code == 200
    assert response.json()["description"] == "Updated water bill"
    assert Decimal(str(response.json()["amount"])) == Decimal("75.50")

    saved = bills_storage.get_bill(session, bill.id)
    assert saved.category == "water"
    assert saved.amount == Decimal("75.50")


def test_update_bill_invalid_amount(client, session):
    member, bill = create_bill(session)

    payload = updated_payload(member.id)
    payload["amount"] = "-10.00"

    response = client.put(
        f"/api/bills/{bill.id}",
        json=payload,
    )

    assert response.status_code == 400
    assert bills_storage.get_bill(session, bill.id).amount == Decimal("100.00")


def test_update_missing_bill(client, session):
    member, _ = create_bill(session)

    response = client.put(
        "/api/bills/9999",
        json=updated_payload(member.id),
    )

    assert response.status_code == 404


def test_delete_bill(client, session):
    _, bill = create_bill(session)
    bill_id = bill.id

    response = client.delete(f"/api/bills/{bill_id}")

    assert response.status_code == 204
    assert client.get(f"/api/bills/{bill_id}").status_code == 404
    assert client.get("/api/bills").json() == []


def test_delete_missing_bill(client):
    response = client.delete("/api/bills/9999")

    assert response.status_code == 404
