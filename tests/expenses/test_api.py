"""Tests for the endpoints under /api/expenses: create, list, read, change, delete.

They use the client fixture of tests/conftest.py: every test gets its own empty
database in memory, so the tests don't affect each other.
"""

import pytest

# Two flatmates who live in the flat since 1 September.
ANA = {"name": "Ana", "move_in": "2026-09-01"}
BEN = {"name": "Ben", "move_in": "2026-09-01"}


def add_member(client, member):
    """Creates a member through the API and returns its id."""
    response = client.post("/api/members", json=member)
    assert response.status_code == 201  # 201 = created
    return response.json()["id"]


def expense(paid_by_id, amount="12.50", description="Groceries"):
    """The JSON of an expense. Only what changes in each test is a parameter."""
    return {
        "date": "2026-11-20",
        "description": description,
        "category": "food",
        "amount": amount,
        "paid_by_id": paid_by_id,
        # How it is split. The API sends these three back too, so the tests that
        # compare the whole answer need them.
        "split": "equal",
        "percentages": [],
        "items": [],
    }


def add_expense(client, paid_by_id, amount="12.50", description="Groceries"):
    """Creates an expense through the API and returns its id."""
    response = client.post(
        "/api/expenses", json=expense(paid_by_id, amount, description)
    )
    assert response.status_code == 201
    return response.json()["id"]


# --- POST and GET /api/expenses: create and list ---------------------------


def test_the_list_is_empty_at_the_start(client):
    assert client.get("/api/expenses").json() == []


def test_create_an_expense(client):
    ana = add_member(client, ANA)

    response = client.post("/api/expenses", json=expense(ana))

    assert response.status_code == 201
    # The API sends back the same data, plus the id the database gave it.
    assert response.json() == {**expense(ana), "id": 1}


def test_the_list_has_the_new_expense(client):
    ana = add_member(client, ANA)
    expense_id = add_expense(client, ana)

    listed = client.get("/api/expenses").json()

    # [e["id"] for e in listed] takes only the id of each expense in the list.
    assert [e["id"] for e in listed] == [expense_id]


# Each value of "amount" runs the same test once: 3 tests in one.
@pytest.mark.parametrize("amount", ["0", "-5.00", "12.505"])
def test_a_wrong_amount_is_an_error(client, amount):
    ana = add_member(client, ANA)

    response = client.post("/api/expenses", json=expense(ana, amount=amount))

    assert response.status_code == 400  # 400 = a rule is broken
    assert client.get("/api/expenses").json() == []  # nothing was saved


def test_a_member_that_does_not_exist_is_an_error(client):
    response = client.post("/api/expenses", json=expense(99))

    assert response.status_code == 400
    assert response.json()["detail"] == "there is no member 99"


def test_an_empty_description_is_an_error(client):
    ana = add_member(client, ANA)

    response = client.post("/api/expenses", json=expense(ana, description=""))

    # 422 = Pydantic says the data has the wrong shape, before storage.py runs.
    assert response.status_code == 422


@pytest.mark.parametrize("category", ["Food", "groceries", "rent", ""])
def test_a_category_that_is_not_in_the_shared_list_is_an_error(client, category):
    payer = add_member(client, ANA)
    response = client.post(
        "/api/expenses", json={**expense(payer), "category": category}
    )

    # 422: the categories are a fixed list, shared with Budgets (categories.py).
    assert response.status_code == 422
    assert client.get("/api/expenses").json() == []


# --- GET /api/expenses/{id}: read one ---------------------------------------


def test_read_one_expense(client):
    ana = add_member(client, ANA)
    expense_id = add_expense(client, ana)

    response = client.get(f"/api/expenses/{expense_id}")

    assert response.status_code == 200  # 200 = OK
    assert response.json() == {**expense(ana), "id": expense_id}


def test_read_an_expense_that_does_not_exist(client):
    # Felipe's case 1 in #18: a missing id gives 404.
    response = client.get("/api/expenses/99")

    assert response.status_code == 404  # 404 = not found


# --- PUT /api/expenses/{id}: change -----------------------------------------


def test_change_an_expense(client):
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    expense_id = add_expense(client, ana)
    changed = expense(ben, amount="20.00")  # Ben paid, and it was 20.00

    response = client.put(f"/api/expenses/{expense_id}", json=changed)

    assert response.status_code == 200
    assert response.json() == {**changed, "id": expense_id}
    # Reading it again gives the new data: it was saved in the database.
    assert client.get(f"/api/expenses/{expense_id}").json()["amount"] == "20.00"


def test_a_change_that_breaks_a_rule_changes_nothing(client):
    # Felipe's case 2 in #18: a broken rule on PUT gives 400 and changes nothing.
    ana = add_member(client, ANA)
    expense_id = add_expense(client, ana, amount="12.50")

    response = client.put(
        f"/api/expenses/{expense_id}", json=expense(ana, amount="-1.00")
    )

    assert response.status_code == 400
    # The expense still has its old amount.
    assert client.get(f"/api/expenses/{expense_id}").json()["amount"] == "12.50"


def test_change_an_expense_that_does_not_exist(client):
    ana = add_member(client, ANA)

    response = client.put("/api/expenses/99", json=expense(ana))

    assert response.status_code == 404


# --- DELETE /api/expenses/{id}: delete --------------------------------------


def test_delete_an_expense(client):
    ana = add_member(client, ANA)
    expense_id = add_expense(client, ana)

    response = client.delete(f"/api/expenses/{expense_id}")

    assert response.status_code == 204  # 204 = done, nothing to send back
    # Felipe's case 3 in #18: after a delete, reading it gives 404.
    assert client.get(f"/api/expenses/{expense_id}").status_code == 404
    assert client.get("/api/expenses").json() == []


def test_delete_an_expense_that_does_not_exist(client):
    response = client.delete("/api/expenses/99")

    assert response.status_code == 404
