"""Tests for the balances: who is owed money (+) and who owes money (-).

balance = what they paid - their share, in Expenses and in the Pot, plus the
settlements already received. balances_to_plan() also counts the settlements
that aren't received yet, because they are already planned.
"""

import datetime
from decimal import Decimal

import pytest

from splitpay.main import app
from splitpay.settlements import storage
from splitpay.settlements.router import get_today
from splitpay.settlements.schemas import NewSettlement

TODAY = datetime.date(2026, 12, 11)

# Ana and Ben live in the flat from September. Carla moves in on 15 November.
ANA = {"name": "Ana", "move_in": "2026-09-01"}
BEN = {"name": "Ben", "move_in": "2026-09-01"}
CARLA = {"name": "Carla", "move_in": "2026-11-15"}


def add(client, route, data):
    """Creates something through the API and returns its id."""
    response = client.post(route, json=data)
    assert response.status_code == 201
    return response.json()["id"]


def flat_with_three_members(client):
    """The same flat in every test.

    - 1 October: Ana pays 60.00 of groceries. Only Ana and Ben live there: 30.00 each.
    - 1 December: Ben puts 30.00 into the pot. The three live there: 10.00 each.

    Ana paid 60, her share is 30 + 10 = 40, so she is owed +20.
    Ben paid 30, his share is 30 + 10 = 40, so he owes -10.
    Carla paid 0, her share is 10, so she owes -10.
    """
    ana = add(client, "/api/members", ANA)
    ben = add(client, "/api/members", BEN)
    carla = add(client, "/api/members", CARLA)
    expense = {
        "date": "2026-10-01",
        "description": "Groceries",
        "category": "food",
        "amount": "60.00",
        "paid_by_id": ana,
    }
    add(client, "/api/expenses", expense)
    deposit = {
        "date": "2026-12-01",
        "description": "Pot",
        "amount": "30.00",
        "member_id": ben,
    }
    add(client, "/api/pot", deposit)
    return ana, ben, carla


def ben_pays_ana_10(session, ana, ben):
    """A settlement of 10.00 from Ben to Ana, still pending."""
    new = NewSettlement(
        from_member_id=ben,
        to_member_id=ana,
        amount=Decimal("10.00"),
        due_date=datetime.date(2026, 12, 20),
    )
    return storage.add_settlement(session, new)


def test_balances_from_expenses_and_the_pot(client, session):
    ana, ben, carla = flat_with_three_members(client)

    balances = storage.balances(session)

    assert balances == {
        ana: Decimal("20.00"),
        ben: Decimal("-10.00"),
        carla: Decimal("-10.00"),
    }
    assert sum(balances.values()) == 0


def test_a_received_settlement_counts(client, session):
    ana, ben, carla = flat_with_three_members(client)
    settlement = ben_pays_ana_10(session, ana, ben)
    storage.mark_received(session, settlement, TODAY, TODAY)

    assert storage.balances(session) == {
        ana: Decimal("10.00"),  # she got 10 of her 20
        ben: Decimal("0.00"),  # he is even
        carla: Decimal("-10.00"),
    }


def test_a_pending_settlement_doesnt_count_yet(client, session):
    ana, ben, carla = flat_with_three_members(client)
    ben_pays_ana_10(session, ana, ben)

    # The money hasn't arrived: the real balances don't change...
    assert storage.balances(session)[ben] == Decimal("-10.00")
    # ...but it is already planned, so new transfers won't ask Ben again.
    assert storage.balances_to_plan(session) == {
        ana: Decimal("10.00"),
        ben: Decimal("0.00"),
        carla: Decimal("-10.00"),
    }


# --- The API: GET /api/settlements/balances and POST /api/settlements/transfers


@pytest.fixture
def pretend_today(client):
    """The API sees TODAY (11 December 2026) as today."""
    app.dependency_overrides[get_today] = lambda: TODAY


def test_get_the_balances(client, pretend_today):
    ana, ben, carla = flat_with_three_members(client)

    response = client.get("/api/settlements/balances")

    assert response.status_code == 200
    assert response.json() == [
        {"member_id": ana, "balance": "20.00"},
        {"member_id": ben, "balance": "-10.00"},
        {"member_id": carla, "balance": "-10.00"},
    ]


def test_create_the_minimum_transfers(client, pretend_today):
    ana, ben, carla = flat_with_three_members(client)

    response = client.post(
        "/api/settlements/transfers", json={"due_date": "2026-12-20"}
    )

    assert response.status_code == 201
    created = response.json()
    # Ben and Carla owe the same, so Ben (the lowest id) goes first.
    assert [(s["from_member_id"], s["to_member_id"], s["amount"]) for s in created] == [
        (ben, ana, "10.00"),
        (carla, ana, "10.00"),
    ]
    assert all(s["status"] == "pending" for s in created)
    assert all(s["due_date"] == "2026-12-20" for s in created)


def test_the_transfers_are_not_created_twice(client, pretend_today):
    flat_with_three_members(client)
    client.post("/api/settlements/transfers", json={"due_date": "2026-12-20"})

    # Nothing was received yet, but everything is already planned.
    response = client.post(
        "/api/settlements/transfers", json={"due_date": "2026-12-20"}
    )

    assert response.status_code == 201
    assert response.json() == []
    assert len(client.get("/api/settlements").json()) == 2


def test_the_due_date_cant_be_in_the_past(client, pretend_today):
    flat_with_three_members(client)

    response = client.post(
        "/api/settlements/transfers", json={"due_date": "2026-12-10"}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "the due date can't be in the past"
    assert client.get("/api/settlements").json() == []
