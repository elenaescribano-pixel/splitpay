"""Tests for GET /api/pot/balance: the balance and the day the pot runs out.

Every test pretends that today is 10 December 2026, so the results are the same
whatever day the tests run.
"""

from datetime import date

import pytest

from splitpay.main import app
from splitpay.pot.router import get_today

TODAY = date(2026, 12, 10)


@pytest.fixture(autouse=True)
def pretend_today(client):
    """Every test in this file sees 10 December 2026 as today."""
    app.dependency_overrides[get_today] = lambda: TODAY


@pytest.fixture
def client_with_member(client):
    """The test client, with one member (id 1) who can use the pot."""
    response = client.post(
        "/api/members", json={"name": "Felipe", "move_in": "2026-09-01"}
    )
    assert response.status_code == 201
    return client


def add_movement(client, day, amount):
    """Adds a movement of member 1 through the API."""
    movement = {
        "date": day,
        "description": "test",
        "amount": amount,
        "member_id": 1,
    }
    response = client.post("/api/pot", json=movement)
    assert response.status_code == 201


def test_an_empty_pot_has_a_balance_of_0_and_no_prediction(client):
    response = client.get("/api/pot/balance")

    assert response.status_code == 200
    assert response.json() == {
        "balance": "0.00",
        "status": "not_enough_data",
        "run_out_date": None,
        "daily_outflow": None,
        "monthly_topups": None,
        "days_left": None,
        "runs_out_soon": False,
    }


def test_the_balance_is_what_went_in_minus_what_came_out(client_with_member):
    add_movement(client_with_member, "2026-11-05", "100.00")
    add_movement(client_with_member, "2026-11-20", "50.50")
    add_movement(client_with_member, "2026-12-01", "-20.25")

    response = client_with_member.get("/api/pot/balance")

    # 100.00 + 50.50 - 20.25 = 130.25
    assert response.json()["balance"] == "130.25"


def test_the_pot_that_loses_money_has_a_run_out_date(client_with_member):
    add_movement(client_with_member, "2026-11-01", "300.00")
    add_movement(client_with_member, "2026-11-20", "-60.00")
    add_movement(client_with_member, "2026-12-05", "-30.00")

    response = client_with_member.get("/api/pot/balance")

    # -90.00 in the last 30 days = 3.00 a day. 210.00 / 3.00 = 70 days after
    # 10 December, which is 18 February.
    assert response.json() == {
        "balance": "210.00",
        "status": "shrinking",
        "run_out_date": "2027-02-18",
        "daily_outflow": "3.00",
        "monthly_topups": "0.00",
        "days_left": 70,
        "runs_out_soon": False,
    }


def test_the_top_ups_of_the_month_make_the_pot_last_longer(client_with_member):
    add_movement(client_with_member, "2026-09-01", "500.00")
    add_movement(client_with_member, "2026-10-15", "100.00")
    add_movement(client_with_member, "2026-11-15", "100.00")
    add_movement(client_with_member, "2026-11-20", "-100.00")
    add_movement(client_with_member, "2026-12-05", "-50.00")

    response = client_with_member.get("/api/pot/balance")

    # -150.00 in 30 days = 5.00 a day, but 200.00 were put in during the last 90
    # days (66.67 a month). The pot loses 2.78 a day and 550.00 last 198 days.
    assert response.json() == {
        "balance": "550.00",
        "status": "shrinking",
        "run_out_date": "2027-06-26",
        "daily_outflow": "2.78",
        "monthly_topups": "66.67",
        "days_left": 198,
        "runs_out_soon": False,
    }


def test_the_alert_is_on_when_the_pot_is_about_to_run_out(client_with_member):
    add_movement(client_with_member, "2026-11-30", "100.00")
    add_movement(client_with_member, "2026-12-06", "-90.00")

    response = client_with_member.get("/api/pot/balance")

    # -90.00 in 10 days = 9.00 a day. The balance is 10.00: 1 day left.
    assert response.json() == {
        "balance": "10.00",
        "status": "shrinking",
        "run_out_date": "2026-12-11",
        "daily_outflow": "9.00",
        "monthly_topups": "0.00",
        "days_left": 1,
        "runs_out_soon": True,
    }


def test_a_growing_pot_has_no_alert(client_with_member):
    add_movement(client_with_member, "2026-10-01", "50.00")
    add_movement(client_with_member, "2026-11-12", "100.00")
    add_movement(client_with_member, "2026-12-01", "-40.00")

    response = client_with_member.get("/api/pot/balance")

    pot = response.json()
    assert pot["status"] == "not_shrinking"
    assert pot["days_left"] is None
    assert pot["runs_out_soon"] is False
