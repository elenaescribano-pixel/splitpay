"""Tests for the shares of the expenses: storage.shares() and the API.

They use the client and session fixtures of tests/conftest.py: every test gets
its own empty database in memory.
"""

from decimal import Decimal

from splitpay.expenses import storage

# Three flatmates. Carla moves in later, on 15 November.
ANA = {"name": "Ana", "move_in": "2026-09-01"}
BEN = {"name": "Ben", "move_in": "2026-09-01"}
CARLA = {"name": "Carla", "move_in": "2026-11-15"}
# Dani lived in the flat in September and October, and moved out on 31 October.
DANI = {"name": "Dani", "move_in": "2026-09-01", "move_out": "2026-10-31"}


def add_member(client, member):
    """Creates a member through the API and returns its id."""
    response = client.post("/api/members", json=member)
    assert response.status_code == 201
    return response.json()["id"]


def expense(day, amount, paid_by_id):
    """The JSON of an expense, so the tests stay short."""
    return {
        "date": day,
        "description": "Groceries",
        "category": "food",
        "amount": amount,
        "paid_by_id": paid_by_id,
    }


def add_expense(client, day, amount, paid_by_id):
    """Creates an expense through the API and returns its id."""
    response = client.post("/api/expenses", json=expense(day, amount, paid_by_id))
    assert response.status_code == 201
    return response.json()["id"]


# --- The rule: the payer must live in the flat that day ---------------------


def test_payer_who_did_not_live_there_yet_is_an_error(client):
    carla = add_member(client, CARLA)
    response = client.post("/api/expenses", json=expense("2026-11-01", "9.00", carla))
    assert response.status_code == 400
    assert "didn't live in the flat" in response.json()["detail"]


def test_payer_who_already_moved_out_is_an_error(client):
    # Felipe's suggestion in #20: Dani left on 31 October, so Dani can't pay on 1 Nov.
    dani = add_member(client, DANI)
    response = client.post("/api/expenses", json=expense("2026-11-01", "9.00", dani))
    assert response.status_code == 400
    assert "didn't live in the flat" in response.json()["detail"]


def test_the_payer_rule_also_works_when_changing_an_expense(client):
    # Felipe's suggestion in #20: the rule is in check_rules, so PUT uses it too.
    ana = add_member(client, ANA)
    carla = add_member(client, CARLA)  # she moves in on 15 November
    expense_id = add_expense(client, "2026-11-01", "9.00", ana)

    # We try to change who paid to Carla, on a day she didn't live there yet.
    changed = expense("2026-11-01", "9.00", carla)
    response = client.put(f"/api/expenses/{expense_id}", json=changed)

    assert response.status_code == 400
    # Nothing changed: Ana is still the one who paid.
    assert client.get(f"/api/expenses/{expense_id}").json()["paid_by_id"] == ana


# --- GET /api/expenses/{id}/shares ------------------------------------------


def test_shares_of_one_expense(client):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    carla = add_member(client, CARLA)
    expense_id = add_expense(client, "2026-11-20", "10.00", ana)

    response = client.get(f"/api/expenses/{expense_id}/shares")
    assert response.status_code == 200
    assert response.json() == [
        {"member_id": ana, "amount": "3.34"},
        {"member_id": ben, "amount": "3.33"},
        {"member_id": carla, "amount": "3.33"},
    ]


def test_only_the_members_living_there_that_day_pay(client):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    add_member(client, CARLA)  # she moves in on 15 November
    expense_id = add_expense(client, "2026-11-01", "10.00", ana)

    response = client.get(f"/api/expenses/{expense_id}/shares")
    assert response.json() == [
        {"member_id": ana, "amount": "5.00"},
        {"member_id": ben, "amount": "5.00"},
    ]


def test_shares_of_an_expense_that_does_not_exist(client):
    response = client.get("/api/expenses/99/shares")
    assert response.status_code == 404


# --- storage.shares(): the totals that Settlements uses ---------------------


def test_shares_with_no_expenses_is_zero_for_everyone(client, session):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    assert storage.shares(session) == {ana: Decimal("0.00"), ben: Decimal("0.00")}


def test_shares_adds_up_all_the_expenses(client, session):
    # The example of Alejandro: Ana pays 90.00 and Ben 30.00, split by three.
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    carla = add_member(client, CARLA)
    add_expense(client, "2026-11-20", "90.00", ana)
    add_expense(client, "2026-11-21", "30.00", ben)

    assert storage.shares(session) == {
        ana: Decimal("40.00"),
        ben: Decimal("40.00"),
        carla: Decimal("40.00"),
    }


def test_shares_change_when_an_expense_is_changed(client, session):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    expense_id = add_expense(client, "2026-11-20", "10.00", ana)

    # Ana changes the amount to 20.00: each one now pays 10.00.
    changed = expense("2026-11-20", "20.00", ana)
    assert client.put(f"/api/expenses/{expense_id}", json=changed).status_code == 200
    assert storage.shares(session) == {ana: Decimal("10.00"), ben: Decimal("10.00")}


def test_shares_change_when_an_expense_is_deleted(client, session):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    expense_id = add_expense(client, "2026-11-20", "10.00", ana)

    assert client.delete(f"/api/expenses/{expense_id}").status_code == 204
    assert storage.shares(session) == {ana: Decimal("0.00"), ben: Decimal("0.00")}
