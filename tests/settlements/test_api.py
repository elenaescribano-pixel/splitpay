"""Tests for the endpoints under /api/settlements."""

import pytest


def add_member(client, name, move_in="2026-09-01", move_out=None):
    member = {"name": name, "move_in": move_in, "move_out": move_out}
    response = client.post("/api/members", json=member)
    assert response.status_code == 201
    return response.json()["id"]


def add_expense(client, paid_by_id, amount, date="2026-11-10"):
    expense = {
        "date": date,
        "description": "Groceries",
        "category": "food",
        "amount": amount,
        "paid_by_id": paid_by_id,
    }
    assert client.post("/api/expenses", json=expense).status_code == 201


def settlement(from_id, to_id, amount="10.00", due="2026-12-01", paid_on=None):
    return {
        "from_member_id": from_id,
        "to_member_id": to_id,
        "amount": amount,
        "due_date": due,
        "paid_on": paid_on,
    }


@pytest.fixture
def flat(client):
    """Three flatmates: Ana, Ben and Carla. Returns their ids."""
    return [add_member(client, name) for name in ("Ana", "Ben", "Carla")]


# Create, read, update and delete ---------------------------------------------


def test_list_is_empty_at_the_start(client):
    assert client.get("/api/settlements").json() == []


def test_create_a_settlement(client, flat):
    ana, ben, _ = flat
    response = client.post("/api/settlements", json=settlement(ben, ana))
    assert response.status_code == 201
    assert response.json() == {"id": 1, **settlement(ben, ana)}
    assert client.get("/api/settlements").json() == [response.json()]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"amount": "0"}, "more than 0"),
        ({"amount": "-5.00"}, "more than 0"),
        ({"amount": "1.005"}, "two decimals"),
        ({"to_member_id": 2}, "themselves"),
        ({"to_member_id": 99}, "no member 99"),
    ],
)
def test_wrong_settlements_are_an_error(client, flat, change, message):
    response = client.post("/api/settlements", json={**settlement(2, 1), **change})
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_read_update_and_delete(client, flat):
    ana, ben, _ = flat
    created = client.post("/api/settlements", json=settlement(ben, ana)).json()
    url = f"/api/settlements/{created['id']}"

    assert client.get(url).json() == created

    paid = settlement(ben, ana, paid_on="2026-11-28")
    assert client.put(url, json=paid).json() == {"id": created["id"], **paid}

    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


def test_a_settlement_that_does_not_exist(client, flat):
    assert client.get("/api/settlements/99").status_code == 404
    assert client.put("/api/settlements/99", json=settlement(2, 1)).status_code == 404
    assert client.delete("/api/settlements/99").status_code == 404


# Balances, plan and overdue payments -----------------------------------------


def balances_of(client):
    rows = client.get("/api/settlements/balances").json()
    return {row["name"]: row["balance"] for row in rows}


def test_balances_split_each_expense_equally(client, flat):
    ana, _, _ = flat
    add_expense(client, ana, "30.00")
    assert balances_of(client) == {"Ana": "20.00", "Ben": "-10.00", "Carla": "-10.00"}


def test_only_members_living_there_share_an_expense(client, flat):
    ana, _, _ = flat
    add_member(client, "Dani", move_in="2026-11-20")  # arrives after the expense
    add_expense(client, ana, "30.00", date="2026-11-10")
    assert balances_of(client)["Dani"] == "0.00"


def test_paid_settlements_change_the_balance(client, flat):
    ana, ben, _ = flat
    add_expense(client, ana, "30.00")
    client.post("/api/settlements", json=settlement(ben, ana, paid_on="2026-11-11"))
    assert balances_of(client) == {"Ana": "10.00", "Ben": "0.00", "Carla": "-10.00"}


def test_the_plan_has_the_minimum_transfers(client, flat):
    ana, ben, carla = flat
    add_expense(client, ana, "30.00")
    plan = client.get("/api/settlements/plan").json()
    assert plan == [
        {"from_member_id": ben, "to_member_id": ana, "amount": "10.00"},
        {"from_member_id": carla, "to_member_id": ana, "amount": "10.00"},
    ]


def test_saving_the_plan_twice_does_not_duplicate_it(client, flat):
    ana, _, _ = flat
    add_expense(client, ana, "30.00")

    first = client.post("/api/settlements/plan", json={"due_date": "2026-12-01"})
    assert first.status_code == 201
    assert len(first.json()) == 2

    second = client.post("/api/settlements/plan", json={"due_date": "2026-12-01"})
    assert second.json() == []
    assert client.get("/api/settlements/plan").json() == []
    assert len(client.get("/api/settlements").json()) == 2


def test_overdue_settlements(client, flat):
    ana, ben, carla = flat
    client.post("/api/settlements", json=settlement(ben, ana, due="2026-11-20"))
    client.post("/api/settlements", json=settlement(carla, ana, due="2026-12-10"))
    client.post(
        "/api/settlements",
        json=settlement(carla, ben, due="2026-11-01", paid_on="2026-11-01"),
    )

    response = client.get("/api/settlements/overdue", params={"today": "2026-12-02"})
    assert response.status_code == 200
    [late] = response.json()
    assert late["from_member_id"] == ben
    assert late["days_overdue"] == 12
