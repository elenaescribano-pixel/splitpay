"""Tests for get one, change and delete a pot movement (/api/pot/{id})."""

import pytest

DEPOSIT = {
    "date": "2026-12-01",
    "description": "Everyone puts in money",
    "amount": "100.00",
    "member_id": 1,
}
WITHDRAWAL = {
    "date": "2026-12-03",
    "description": "Cleaning products",
    "amount": "-40.00",
    "member_id": 1,
}


@pytest.fixture
def client_with_pot(client):
    """The test client, with one member, a deposit of 100.00 (id 1) and a
    withdrawal of 40.00 (id 2). The balance is 60.00."""
    response = client.post(
        "/api/members", json={"name": "Felipe", "move_in": "2026-09-01"}
    )
    assert response.status_code == 201
    assert client.post("/api/pot", json=DEPOSIT).status_code == 201
    assert client.post("/api/pot", json=WITHDRAWAL).status_code == 201
    return client


def balance(client):
    return client.get("/api/pot/balance").json()["balance"]


def test_get_one_movement(client_with_pot):
    response = client_with_pot.get("/api/pot/2")

    assert response.status_code == 200
    assert response.json() == {**WITHDRAWAL, "id": 2}


def test_change_a_movement(client_with_pot):
    new = {**WITHDRAWAL, "description": "Cleaning and a mop", "amount": "-45.50"}

    response = client_with_pot.put("/api/pot/2", json=new)

    assert response.status_code == 200
    assert response.json() == {**new, "id": 2}
    assert client_with_pot.get("/api/pot/2").json() == {**new, "id": 2}
    # 100.00 - 45.50 = 54.50
    assert balance(client_with_pot) == "54.50"


def test_delete_a_movement(client_with_pot):
    response = client_with_pot.delete("/api/pot/2")

    assert response.status_code == 204
    assert client_with_pot.get("/api/pot/2").status_code == 404
    assert [m["id"] for m in client_with_pot.get("/api/pot").json()] == [1]
    # The 40.00 are back in the pot.
    assert balance(client_with_pot) == "100.00"


def test_delete_a_deposit_that_was_already_spent_is_an_error(client_with_pot):
    # Without the deposit of 100.00 the pot would have -40.00.
    response = client_with_pot.delete("/api/pot/1")

    assert response.status_code == 400
    assert response.json()["detail"] == "the pot would go below 0 without this movement"
    assert client_with_pot.get("/api/pot/1").status_code == 200
    assert balance(client_with_pot) == "60.00"


def test_get_a_movement_that_does_not_exist_is_404(client_with_pot):
    response = client_with_pot.get("/api/pot/99")

    assert response.status_code == 404
    assert response.json()["detail"] == "there is no pot movement 99"


def test_delete_a_movement_that_does_not_exist_is_404(client_with_pot):
    response = client_with_pot.delete("/api/pot/99")

    assert response.status_code == 404
    assert response.json()["detail"] == "there is no pot movement 99"
