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
    }
