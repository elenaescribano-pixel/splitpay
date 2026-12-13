"""Tests for GET /api/dashboard: the summary that combines all the modules."""

import datetime
from decimal import Decimal

import pytest

from splitpay.dashboard.router import get_today
from splitpay.main import app

TODAY = datetime.date(2026, 12, 10)  # the dashboard shows December 2026


def add(client, route, data):
    """Creates something through the API and returns it."""
    response = client.post(route, json=data)
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def today(client):
    """Pretend that today is 10 December 2026."""
    app.dependency_overrides[get_today] = lambda: TODAY
    return client


@pytest.fixture
def flat(today):
    """A flat with data in every module, in December and in November.

    Only the December data counts for spent, bills and budgets.
    """
    client = today
    ana = add(client, "/api/members", {"name": "Ana", "move_in": "2026-09-01"})
    ben = add(client, "/api/members", {"name": "Ben", "move_in": "2026-09-01"})
    # Cleo moved out in November, so she doesn't live in the flat in December.
    add(
        client,
        "/api/members",
        {"name": "Cleo", "move_in": "2026-09-01", "move_out": "2026-11-15"},
    )

    def expense(amount, day, paid_by):
        return {
            "date": day,
            "description": "groceries",
            "category": "food",
            "amount": amount,
            "paid_by_id": paid_by["id"],
        }

    add(client, "/api/expenses", expense("50.00", "2026-12-02", ana))
    add(client, "/api/expenses", expense("99.00", "2026-11-28", ben))  # November

    def bill(amount, start, end, paid_by):
        return {
            "category": "electricity",
            "description": "light",
            "amount": amount,
            "period_start": start,
            "period_end": end,
            "paid_by_id": paid_by["id"],
        }

    add(client, "/api/bills", bill("60.00", "2026-12-01", "2026-12-31", ana))
    add(client, "/api/bills", bill("30.00", "2026-11-01", "2026-11-30", ben))

    add(
        client,
        "/api/pot",
        {
            "date": "2026-12-01",
            "description": "first deposit",
            "amount": "100.00",
            "member_id": ana["id"],
        },
    )

    # Food: 50.00 of 100.00 spent after 10 of 31 days, so it goes too fast.
    # Leisure: nothing spent yet, so it isn't at risk.
    for category, amount in (("food", "100.00"), ("leisure", "300.00")):
        add(
            client,
            "/api/budgets",
            {
                "category": category,
                "month": "2026-12",
                "amount": amount,
                "created_by_id": ana["id"],
            },
        )

    # Ben should have paid Ana by 5 December, and hasn't: one late payment.
    add(
        client,
        "/api/settlements",
        {
            "from_member_id": ben["id"],
            "to_member_id": ana["id"],
            "amount": "10.00",
            "due_date": "2026-12-05",
        },
    )
    return client


def test_an_empty_flat(today):
    response = today.get("/api/dashboard")

    assert response.status_code == 200
    assert response.json() == {
        "month": "2026-12",
        "members_living": 0,
        "spent": "0.00",
        "bills": "0.00",
        "pot_balance": "0.00",
        "pot_run_out_date": None,
        "pot_runs_out_soon": False,
        "budgets_at_risk": [],
        "balances": [],
        "overdue": 0,
    }


def test_each_card_only_counts_this_month(flat):
    data = flat.get("/api/dashboard").json()

    assert data["month"] == "2026-12"
    assert data["members_living"] == 2  # Ana and Ben, not Cleo
    assert data["spent"] == "50.00"  # not the 99.00 of November
    assert data["bills"] == "60.00"  # not the 30.00 of November
    assert data["pot_balance"] == "100.00"
    assert data["budgets_at_risk"] == ["food"]
    assert data["overdue"] == 1


def test_the_balances_have_names_and_add_up_to_zero(flat):
    balances = flat.get("/api/dashboard").json()["balances"]

    assert [b["name"] for b in balances] == ["Ana", "Ben", "Cleo"]
    assert sum(Decimal(b["balance"]) for b in balances) == 0
