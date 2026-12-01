"""Tests for the endpoints under /api/members."""

LORENA = {"name": "Lorena", "move_in": "2026-09-01"}
ELENA = {"name": "Elena", "move_in": "2026-11-20", "move_out": None}


def add(client, member):
    response = client.post("/api/members", json=member)
    assert response.status_code == 201
    return response.json()


def test_list_is_empty_at_the_start(client):
    assert client.get("/api/members").json() == []


def test_create_a_member(client):
    created = add(client, LORENA)
    assert created == {
        "id": 1,
        "name": "Lorena",
        "move_in": "2026-09-01",
        "move_out": None,
    }
    assert client.get("/api/members").json() == [created]


def test_read_one_member(client):
    created = add(client, LORENA)
    response = client.get(f"/api/members/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_read_a_member_that_does_not_exist(client):
    response = client.get("/api/members/99")
    assert response.status_code == 404
    assert response.json()["detail"] == "there is no member 99"


def test_move_out_before_move_in_is_an_error(client):
    response = client.post(
        "/api/members",
        json={"name": "Mads", "move_in": "2026-11-10", "move_out": "2026-11-01"},
    )
    assert response.status_code == 400
    assert "move-out" in response.json()["detail"]


def test_blank_name_is_an_error(client):
    response = client.post(
        "/api/members", json={"name": "   ", "move_in": "2026-11-10"}
    )
    assert response.status_code == 400


def test_missing_name_is_an_error(client):
    response = client.post("/api/members", json={"move_in": "2026-11-10"})
    assert response.status_code == 422


def test_update_a_member(client):
    created = add(client, LORENA)
    changed = {"name": "Lorena S.", "move_in": "2026-09-01", "move_out": "2026-12-31"}
    response = client.put(f"/api/members/{created['id']}", json=changed)
    assert response.status_code == 200
    assert response.json() == {"id": created["id"], **changed}


def test_update_with_wrong_dates_is_an_error(client):
    created = add(client, LORENA)
    response = client.put(
        f"/api/members/{created['id']}",
        json={"name": "Lorena", "move_in": "2026-09-01", "move_out": "2026-08-01"},
    )
    assert response.status_code == 400


def test_update_a_member_that_does_not_exist(client):
    response = client.put("/api/members/99", json=LORENA)
    assert response.status_code == 404


def test_delete_a_member(client):
    created = add(client, LORENA)
    response = client.delete(f"/api/members/{created['id']}")
    assert response.status_code == 204
    assert client.get("/api/members").json() == []


def test_delete_a_member_that_does_not_exist(client):
    assert client.delete("/api/members/99").status_code == 404


def test_cannot_delete_a_member_who_paid_an_expense(client):
    created = add(client, LORENA)
    expense = {
        "date": "2026-11-02",
        "description": "Groceries",
        "category": "food",
        "amount": "12.50",
        "paid_by_id": created["id"],
    }
    assert client.post("/api/expenses", json=expense).status_code == 201

    response = client.delete(f"/api/members/{created['id']}")
    assert response.status_code == 400
    assert client.get(f"/api/members/{created['id']}").status_code == 200


def test_days_per_member(client):
    lorena = add(client, LORENA)
    elena = add(client, ELENA)
    response = client.get("/api/members/days", params={"month": "2026-11"})
    assert response.status_code == 200
    assert response.json() == [
        {
            "member_id": lorena["id"],
            "name": "Lorena",
            "month": "2026-11",
            "days": 30,
            "days_in_month": 30,
        },
        {
            "member_id": elena["id"],
            "name": "Elena",
            "month": "2026-11",
            "days": 11,
            "days_in_month": 30,
        },
    ]


def test_days_with_a_wrong_month_is_an_error(client):
    response = client.get("/api/members/days", params={"month": "2026-13"})
    assert response.status_code == 400


def test_the_members_page_loads(client):
    response = client.get("/members")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
