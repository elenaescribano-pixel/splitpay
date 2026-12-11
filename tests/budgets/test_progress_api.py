"""Tests for GET /api/budgets/progress: how every budget of a month is going."""

import datetime

import pytest

from splitpay.budgets.router import get_today
from splitpay.main import app

TODAY = datetime.date(2026, 12, 10)  # 10 of the 31 days of December have passed
FOOD = {"category": "food", "month": "2026-12", "amount": "310.00", "created_by_id": 1}
LEISURE = {
    "category": "leisure",
    "month": "2026-12",
    "amount": "60.00",
    "created_by_id": 1,
}


def add(client, route, data):
    """Creates something through the API and returns it."""
    response = client.post(route, json=data)
    assert response.status_code == 201
    return response.json()


def expense(category, amount, day):
    """An expense paid by member 1."""
    return {
        "date": day,
        "description": "test",
        "category": category,
        "amount": amount,
        "paid_by_id": 1,
    }


@pytest.fixture
def flat(client):
    """Member 1, a food budget of 310.00 for December, and some expenses.

    Food in December: 50.00 + 30.00 = 80.00. The food expense of November and
    the cleaning expense don't count for the food budget of December.
    """
    app.dependency_overrides[get_today] = lambda: TODAY
    add(client, "/api/members", {"name": "Juan", "move_in": "2026-09-01"})
    add(client, "/api/budgets", FOOD)
    add(client, "/api/expenses", expense("food", "50.00", "2026-12-02"))
    add(client, "/api/expenses", expense("food", "30.00", "2026-12-08"))
    add(client, "/api/expenses", expense("food", "99.00", "2026-11-28"))
    add(client, "/api/expenses", expense("cleaning", "12.00", "2026-12-05"))
    return client


def test_the_progress_of_a_month(flat):
    response = flat.get("/api/budgets/progress", params={"month": "2026-12"})

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "category": "food",
            "month": "2026-12",
            "amount": "310.00",
            "created_by_id": 1,
            "spent": "80.00",
            "percent_spent": "25.8",
            "expected_by_now": "100.00",
            "forecast": "248.00",
            "pace": "on_track",
        }
    ]


def test_without_a_month_it_is_the_current_month(flat):
    response = flat.get("/api/budgets/progress")

    assert [b["month"] for b in response.json()] == ["2026-12"]


def test_a_budget_with_no_expenses_has_spent_nothing(flat):
    add(flat, "/api/budgets", LEISURE)

    progress = flat.get("/api/budgets/progress", params={"month": "2026-12"}).json()

    leisure = next(b for b in progress if b["category"] == "leisure")
    assert leisure["spent"] == "0.00"
    assert leisure["pace"] == "on_track"


def test_a_month_without_budgets_is_an_empty_list(flat):
    response = flat.get("/api/budgets/progress", params={"month": "2027-01"})

    assert response.json() == []


def test_a_wrong_month_is_an_error(flat):
    response = flat.get("/api/budgets/progress", params={"month": "2026-13"})

    assert response.status_code == 422
