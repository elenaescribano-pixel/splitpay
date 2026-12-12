"""Tests for the item split of an expense, through the API.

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


def item(description, price, member_ids):
    """The JSON of one item, as the API wants it."""
    return {"description": description, "price": price, "member_ids": member_ids}


def item_expense(paid_by_id, items, amount="30.00"):
    """The JSON of an expense with an item split."""
    return {
        "date": "2026-11-20",
        "description": "Dinner shopping",
        "category": "food",
        "amount": amount,
        "paid_by_id": paid_by_id,
        "split": "item",
        "items": items,
    }


def add_three(client):
    """Creates Ana, Ben and Carla, and returns their ids."""
    return [add_member(client, m) for m in (ANA, BEN, CARLA)]


# --- Creating an expense with an item split ---------------------------------


def test_create_an_expense_with_an_item_split(client):
    ana, ben, carla = add_three(client)
    items = [item("Bread", "6", [ana, ben, carla]), item("Wine", "24", [ana, ben])]

    response = client.post("/api/expenses", json=item_expense(ana, items))

    assert response.status_code == 201
    assert response.json()["split"] == "item"
    # The API sends the items back, with the prices with two decimals.
    assert response.json()["items"] == [
        item("Bread", "6.00", [ana, ben, carla]),
        item("Wine", "24.00", [ana, ben]),
    ]


def test_each_item_is_split_between_the_members_who_use_it(client):
    ana, ben, carla = add_three(client)
    items = [item("Bread", "6", [ana, ben, carla]), item("Wine", "24", [ana, ben])]
    body = item_expense(ana, items)
    expense_id = client.post("/api/expenses", json=body).json()["id"]

    response = client.get(f"/api/expenses/{expense_id}/shares")

    # Carla only pays her part of the bread: 2.00.
    assert response.json() == [
        {"member_id": ana, "amount": "14.00"},
        {"member_id": ben, "amount": "14.00"},
        {"member_id": carla, "amount": "2.00"},
    ]


# --- The rules (400) --------------------------------------------------------


# Each case is (the items, a piece of the error message). The ids 1, 2 and 3
# are Ana, Ben and Carla, created in this order in an empty database.
@pytest.mark.parametrize(
    ("items", "message"),
    [
        ([item("Bread", "6", [1]), item("Wine", "20", [1])], "add up to 26"),
        ([item("Bread", "30", [])], "nobody uses Bread"),
        ([item("Bread", "30", [1, 1])], "more than once in Bread"),
        ([item("Bread", "30", [99])], "no member 99"),
        ([item("Bread", "0", [1]), item("Wine", "30", [1])], "more than 0"),
        ([item("Bread", "29.999", [1]), item("Wine", "0.001", [1])], "two decimals"),
        ([], "needs the items"),
    ],
)
def test_wrong_items_are_an_error(client, items, message):
    add_three(client)

    response = client.post("/api/expenses", json=item_expense(1, items))

    assert response.status_code == 400
    assert message in response.json()["detail"]
    assert client.get("/api/expenses").json() == []  # nothing was saved


def test_items_in_an_equal_split_are_an_error(client):
    ana = add_member(client, ANA)
    body = item_expense(ana, [item("Bread", "30", [ana])])
    body["split"] = "equal"  # equal split, but with items

    response = client.post("/api/expenses", json=body)

    assert response.status_code == 400
    assert "only for an item split" in response.json()["detail"]


def test_percentages_in_an_item_split_are_an_error(client):
    ana = add_member(client, ANA)
    body = item_expense(ana, [item("Bread", "30", [ana])])
    body["percentages"] = [{"member_id": ana, "percent": "100"}]

    response = client.post("/api/expenses", json=body)

    assert response.status_code == 400
    assert "only for a percent split" in response.json()["detail"]


# --- Changing and deleting --------------------------------------------------


def test_change_the_items_of_an_expense(client):
    ana, ben, carla = add_three(client)
    body = item_expense(ana, [item("Bread", "30", [ana, ben, carla])])
    expense_id = client.post("/api/expenses", json=body).json()["id"]

    # Now the whole 30.00 is wine for Ana and Ben only.
    body["items"] = [item("Wine", "30", [ana, ben])]
    response = client.put(f"/api/expenses/{expense_id}", json=body)

    assert response.status_code == 200
    assert response.json()["items"] == [item("Wine", "30.00", [ana, ben])]
    shares = client.get(f"/api/expenses/{expense_id}/shares").json()
    assert shares == [
        {"member_id": ana, "amount": "15.00"},
        {"member_id": ben, "amount": "15.00"},
    ]


def test_delete_an_expense_with_items(client):
    ana, ben, carla = add_three(client)
    body = item_expense(ana, [item("Bread", "30", [ana, ben, carla])])
    expense_id = client.post("/api/expenses", json=body).json()["id"]

    assert client.delete(f"/api/expenses/{expense_id}").status_code == 204
    # Its items and their users are deleted too (cascade in models.py), so
    # Carla can be deleted now: nothing in the database points to her any more.
    assert client.delete(f"/api/members/{carla}").status_code == 204


# --- shares(): the totals for Settlements -----------------------------------


def test_shares_adds_up_item_splits_too(client, session):
    ana, ben, carla = add_three(client)
    # An equal split of 30.00 between the three: 10.00 each.
    equal = item_expense(ana, [])
    equal["split"] = "equal"
    client.post("/api/expenses", json=equal)
    # An item split of 30.00: wine for Ana and Ben, 15.00 each.
    client.post("/api/expenses", json=item_expense(ben, [item("Wine", "30", [1, 2])]))

    assert storage.shares(session) == {
        ana: Decimal("25.00"),
        ben: Decimal("25.00"),
        carla: Decimal("10.00"),
    }
