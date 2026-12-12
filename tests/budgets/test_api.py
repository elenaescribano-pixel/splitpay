"""Tests for the endpoints under /api/budgets."""

from typing import get_args

import pytest

from splitpay.categories import Category

FOOD = {"category": "food", "month": "2026-12", "amount": "150.00", "created_by_id": 1}


@pytest.fixture
def client_with_member(client):
    """The test client, with one member (id 1) who can create budgets."""
    response = client.post(
        "/api/members", json={"name": "Juan", "move_in": "2026-09-01"}
    )
    assert response.status_code == 201
    return client


def test_list_is_empty_at_the_start(client):
    assert client.get("/api/budgets").json() == []


def test_create_a_budget(client_with_member):
    response = client_with_member.post("/api/budgets", json=FOOD)

    assert response.status_code == 201
    assert response.json() == {**FOOD, "id": 1}
    assert client_with_member.get("/api/budgets").json() == [{**FOOD, "id": 1}]


def test_the_list_has_the_newest_month_first(client_with_member):
    november = {**FOOD, "month": "2026-11"}
    cleaning = {**FOOD, "category": "cleaning", "amount": "20.00"}
    for budget in (november, FOOD, cleaning):
        assert client_with_member.post("/api/budgets", json=budget).status_code == 201

    listed = client_with_member.get("/api/budgets").json()

    assert [(b["month"], b["category"]) for b in listed] == [
        ("2026-12", "cleaning"),
        ("2026-12", "food"),
        ("2026-11", "food"),
    ]


def test_two_budgets_for_the_same_category_and_month_is_an_error(client_with_member):
    client_with_member.post("/api/budgets", json=FOOD)

    response = client_with_member.post("/api/budgets", json=FOOD)

    assert response.status_code == 400
    assert response.json()["detail"] == "there is already a budget for food in 2026-12"


@pytest.mark.parametrize("amount", ["0", "-10.00", "10.005"])
def test_a_wrong_amount_is_an_error(client_with_member, amount):
    response = client_with_member.post("/api/budgets", json={**FOOD, "amount": amount})

    assert response.status_code == 400
    assert client_with_member.get("/api/budgets").json() == []


def test_a_member_that_does_not_exist_is_an_error(client):
    response = client.post("/api/budgets", json={**FOOD, "created_by_id": 99})

    assert response.status_code == 400
    assert response.json()["detail"] == "there is no member 99"


@pytest.mark.parametrize("month", ["2026-13", "2026-1", "December"])
def test_a_wrong_month_is_an_error(client_with_member, month):
    response = client_with_member.post("/api/budgets", json={**FOOD, "month": month})

    assert response.status_code == 422


@pytest.mark.parametrize("category", ["Food", "groceries", "rent", ""])
def test_a_category_that_is_not_in_the_shared_list_is_an_error(
    client_with_member, category
):
    response = client_with_member.post(
        "/api/budgets", json={**FOOD, "category": category}
    )

    # 422: the categories are a fixed list, shared with Expenses (categories.py).
    assert response.status_code == 422


@pytest.mark.parametrize("category", get_args(Category))
def test_every_shared_category_can_have_a_budget(client_with_member, category):
    response = client_with_member.post(
        "/api/budgets", json={**FOOD, "category": category}
    )

    assert response.status_code == 201


def test_a_missing_category_is_an_error(client_with_member):
    budget = {key: value for key, value in FOOD.items() if key != "category"}

    response = client_with_member.post("/api/budgets", json=budget)

    assert response.status_code == 422


def test_read_one_budget(client_with_member):
    created = client_with_member.post("/api/budgets", json=FOOD).json()

    response = client_with_member.get(f"/api/budgets/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_read_a_budget_that_does_not_exist(client):
    response = client.get("/api/budgets/99")

    assert response.status_code == 404
    assert response.json()["detail"] == "there is no budget 99"


def test_change_a_budget(client_with_member):
    created = client_with_member.post("/api/budgets", json=FOOD).json()
    changed = {**FOOD, "amount": "180.00"}

    response = client_with_member.put(f"/api/budgets/{created['id']}", json=changed)

    assert response.status_code == 200
    assert response.json() == {**changed, "id": created["id"]}
    assert client_with_member.get("/api/budgets").json() == [response.json()]


def test_change_to_the_category_and_month_of_another_budget_is_an_error(
    client_with_member,
):
    client_with_member.post("/api/budgets", json=FOOD)
    cleaning = client_with_member.post(
        "/api/budgets", json={**FOOD, "category": "cleaning"}
    ).json()

    response = client_with_member.put(f"/api/budgets/{cleaning['id']}", json=FOOD)

    assert response.status_code == 400
    assert response.json()["detail"] == "there is already a budget for food in 2026-12"


def test_change_with_a_wrong_amount_changes_nothing(client_with_member):
    created = client_with_member.post("/api/budgets", json=FOOD).json()

    response = client_with_member.put(
        f"/api/budgets/{created['id']}", json={**FOOD, "amount": "0"}
    )

    assert response.status_code == 400
    assert client_with_member.get(f"/api/budgets/{created['id']}").json() == created


def test_change_a_budget_that_does_not_exist(client_with_member):
    response = client_with_member.put("/api/budgets/99", json=FOOD)

    assert response.status_code == 404


def test_delete_a_budget(client_with_member):
    created = client_with_member.post("/api/budgets", json=FOOD).json()

    response = client_with_member.delete(f"/api/budgets/{created['id']}")

    assert response.status_code == 204
    assert client_with_member.get(f"/api/budgets/{created['id']}").status_code == 404
    assert client_with_member.get("/api/budgets").json() == []


def test_delete_a_budget_that_does_not_exist(client):
    response = client.delete("/api/budgets/99")

    assert response.status_code == 404
    assert response.json()["detail"] == "there is no budget 99"


def test_after_deleting_the_same_category_and_month_can_be_added_again(
    client_with_member,
):
    created = client_with_member.post("/api/budgets", json=FOOD).json()
    client_with_member.delete(f"/api/budgets/{created['id']}")

    response = client_with_member.post("/api/budgets", json=FOOD)

    assert response.status_code == 201
