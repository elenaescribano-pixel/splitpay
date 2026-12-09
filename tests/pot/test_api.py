"""Tests for the endpoints POST /api/pot and GET /api/pot, and their rules."""

import pytest

DEPOSIT = {
    "date": "2026-12-01",
    "description": "Everyone puts in money",
    "amount": "100.00",
    "member_id": 1,
}


@pytest.fixture
def client_with_member(client):
    """The test client, with one member (id 1) who can use the pot."""
    response = client.post(
        "/api/members", json={"name": "Felipe", "move_in": "2026-09-01"}
    )
    assert response.status_code == 201
    return client


def test_list_is_empty_at_the_start(client):
    assert client.get("/api/pot").json() == []


def test_put_money_into_the_pot(client_with_member):
    response = client_with_member.post("/api/pot", json=DEPOSIT)

    assert response.status_code == 201
    assert response.json() == {**DEPOSIT, "id": 1}
    assert client_with_member.get("/api/pot").json() == [{**DEPOSIT, "id": 1}]


def test_an_amount_of_0_is_an_error(client_with_member):
    response = client_with_member.post("/api/pot", json={**DEPOSIT, "amount": "0.00"})

    assert response.status_code == 400
    assert response.json()["detail"] == "the amount can't be 0"
    assert client_with_member.get("/api/pot").json() == []


def test_more_than_two_decimals_is_an_error(client_with_member):
    response = client_with_member.post("/api/pot", json={**DEPOSIT, "amount": "10.005"})

    assert response.status_code == 400
    assert response.json()["detail"] == "10.005 has more than two decimals"


def test_a_member_that_does_not_exist_is_an_error(client):
    response = client.post("/api/pot", json={**DEPOSIT, "member_id": 99})

    assert response.status_code == 400
    assert response.json()["detail"] == "there is no member 99"


def test_taking_out_more_than_there_is_is_an_error(client_with_member):
    client_with_member.post("/api/pot", json=DEPOSIT)

    response = client_with_member.post(
        "/api/pot", json={**DEPOSIT, "amount": "-100.01"}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "the pot doesn't have enough money"
    assert len(client_with_member.get("/api/pot").json()) == 1


# --- GET /pot: the web page -------------------------------------------------


def test_the_pot_page(client):
    response = client.get("/pot")

    assert response.status_code == 200
    # The answer is a web page (HTML), not JSON.
    assert response.headers["content-type"].startswith("text/html")
    assert "<h1>Pot</h1>" in response.text
