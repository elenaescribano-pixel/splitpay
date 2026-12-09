"""Tests for the percent split of an expense, through the API.

They use the client and session fixtures of tests/conftest.py: every test gets
its own empty database in memory.
"""

from decimal import Decimal

import pytest

from splitpay.expenses import storage

# Three flatmates who live in the flat since 1 September.
ANA = {"name": "Ana", "move_in": "2026-09-01"}
BEN = {"name": "Ben", "move_in": "2026-09-01"}
CARLA = {"name": "Carla", "move_in": "2026-09-01"}


def add_member(client, member):
    """Creates a member through the API and returns its id."""
    response = client.post("/api/members", json=member)
    assert response.status_code == 201
    return response.json()["id"]


def percent_expense(paid_by_id, percentages, amount="10.00"):
    """The JSON of an expense with a percent split.

    percentages is {member id: percent}, for example {1: "50", 2: "50"}.
    """
    return {
        "date": "2026-11-20",
        "description": "New sofa",
        "category": "household",
        "amount": amount,
        "paid_by_id": paid_by_id,
        "split": "percent",
        # {1: "50"} becomes [{"member_id": 1, "percent": "50"}], as the API wants.
        "percentages": [
            {"member_id": member_id, "percent": percent}
            for member_id, percent in percentages.items()
        ],
    }


# --- Creating an expense with a percent split -------------------------------


def test_create_an_expense_with_a_percent_split(client):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)

    response = client.post(
        "/api/expenses", json=percent_expense(ana, {ana: "70", ben: "30"})
    )

    assert response.status_code == 201
    assert response.json()["split"] == "percent"
    # The API sends the percentages back with two decimals.
    assert response.json()["percentages"] == [
        {"member_id": ana, "percent": "70.00"},
        {"member_id": ben, "percent": "30.00"},
    ]


def test_the_shares_follow_the_percentages(client):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    carla = add_member(client, CARLA)
    body = percent_expense(ana, {ana: "50", ben: "25", carla: "25"})
    expense_id = client.post("/api/expenses", json=body).json()["id"]

    response = client.get(f"/api/expenses/{expense_id}/shares")

    assert response.json() == [
        {"member_id": ana, "amount": "5.00"},
        {"member_id": ben, "amount": "2.50"},
        {"member_id": carla, "amount": "2.50"},
    ]


def test_only_the_members_with_a_percentage_pay(client):
    # Carla lives in the flat, but she isn't in the percentages: she pays nothing.
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    add_member(client, CARLA)
    body = percent_expense(ana, {ana: "50", ben: "50"})
    expense_id = client.post("/api/expenses", json=body).json()["id"]

    response = client.get(f"/api/expenses/{expense_id}/shares")

    assert [s["member_id"] for s in response.json()] == [ana, ben]


# --- The rules (400) --------------------------------------------------------


# Each case is (the percentages, a piece of the error message). The ids 1, 2 and
# 3 are Ana, Ben and Carla, created in this order in an empty database.
@pytest.mark.parametrize(
    ("percentages", "message"),
    [
        ({1: "50", 2: "40"}, "add up to 90"),  # not 100
        ({1: "60", 2: "60"}, "add up to 120"),  # more than 100
        ({1: "100", 2: "0"}, "more than 0"),  # a member with 0%
        ({1: "50", 99: "50"}, "no member 99"),  # a member that doesn't exist
        ({1: "33.333", 2: "66.667"}, "more than two decimals"),
        ({}, "needs the percentages"),  # percent split with no percentages
    ],
)
def test_wrong_percentages_are_an_error(client, percentages, message):
    for member in (ANA, BEN, CARLA):
        add_member(client, member)

    response = client.post("/api/expenses", json=percent_expense(1, percentages))

    assert response.status_code == 400
    assert message in response.json()["detail"]
    assert client.get("/api/expenses").json() == []  # nothing was saved


def test_a_member_twice_is_an_error(client):
    ana = add_member(client, ANA)
    body = percent_expense(ana, {ana: "50"})
    # The same member twice, 50% each time: it adds up to 100, but it's wrong.
    body["percentages"].append({"member_id": ana, "percent": "50"})

    response = client.post("/api/expenses", json=body)

    assert response.status_code == 400
    assert "more than once" in response.json()["detail"]


def test_percentages_in_an_equal_split_are_an_error(client):
    ana = add_member(client, ANA)
    body = percent_expense(ana, {ana: "100"})
    body["split"] = "equal"  # equal split, but with percentages

    response = client.post("/api/expenses", json=body)

    assert response.status_code == 400
    assert "only for a percent split" in response.json()["detail"]


def test_an_unknown_kind_of_split_is_an_error(client):
    ana = add_member(client, ANA)
    body = percent_expense(ana, {ana: "100"})
    body["split"] = "by magic"

    response = client.post("/api/expenses", json=body)

    # 422: Pydantic only accepts "equal" or "percent" (Literal in schemas.py).
    assert response.status_code == 422


# --- Changing and deleting --------------------------------------------------


def test_change_a_percent_split_to_an_equal_split(client):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    body = percent_expense(ana, {ana: "90", ben: "10"})
    expense_id = client.post("/api/expenses", json=body).json()["id"]

    # The same expense, now split equally and with no percentages.
    body["split"] = "equal"
    body["percentages"] = []
    response = client.put(f"/api/expenses/{expense_id}", json=body)

    assert response.status_code == 200
    assert response.json()["percentages"] == []  # the old ones are gone
    shares = client.get(f"/api/expenses/{expense_id}/shares").json()
    assert [s["amount"] for s in shares] == ["5.00", "5.00"]


def test_delete_an_expense_with_percentages(client, session):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    body = percent_expense(ana, {ana: "50", ben: "50"})
    expense_id = client.post("/api/expenses", json=body).json()["id"]

    assert client.delete(f"/api/expenses/{expense_id}").status_code == 204
    # Its percentages are deleted too (cascade in models.py), so the member
    # can be deleted now: nothing in the database points to them any more.
    assert client.delete(f"/api/members/{ben}").status_code == 204


# --- shares(): the totals for Settlements -----------------------------------


def test_shares_adds_up_equal_and_percent_splits(client, session):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    # An equal split of 10.00: 5.00 each.
    equal = percent_expense(ana, {})
    equal["split"] = "equal"
    client.post("/api/expenses", json=equal)
    # A percent split of 10.00: Ana 80% (8.00) and Ben 20% (2.00).
    client.post("/api/expenses", json=percent_expense(ben, {ana: "80", ben: "20"}))

    # Settlements gets the totals the same way, whatever the kind of split.
    assert storage.shares(session) == {ana: Decimal("13.00"), ben: Decimal("7.00")}
