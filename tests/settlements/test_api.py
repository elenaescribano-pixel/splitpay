"""Tests for the endpoints under /api/settlements.

Every test pretends that today is 3 December 2026, so the results are the same
whatever day the tests run.
"""

from datetime import date

import pytest

from splitpay.main import app
from splitpay.settlements.router import get_today

TODAY = date(2026, 12, 3)


@pytest.fixture(autouse=True)
def pretend_today(client):
    """Every test in this file sees 3 December 2026 as today."""
    app.dependency_overrides[get_today] = lambda: TODAY


@pytest.fixture
def ana_and_ben(client):
    """Two members: Ana (id 1) and Ben (id 2)."""
    ids = []
    for name in ("Ana", "Ben"):
        response = client.post(
            "/api/members", json={"name": name, "move_in": "2026-09-01"}
        )
        ids.append(response.json()["id"])
    return ids


def settlement(from_id, to_id, amount="10.00", due_date="2026-12-10"):
    """The JSON to create a settlement."""
    return {
        "from_member_id": from_id,
        "to_member_id": to_id,
        "amount": amount,
        "due_date": due_date,
    }


def create(client, data):
    """Creates a settlement and returns it as the API sends it back."""
    response = client.post("/api/settlements", json=data)
    assert response.status_code == 201
    return response.json()


# Create and read ---------------------------------------------------------------


def test_list_is_empty_at_the_start(client):
    assert client.get("/api/settlements").json() == []


def test_create_a_settlement(client, ana_and_ben):
    ana, ben = ana_and_ben
    created = create(client, settlement(ben, ana, amount="10"))
    assert created == {
        "id": 1,
        "from_member_id": ben,
        "to_member_id": ana,
        "amount": "10.00",
        "due_date": "2026-12-10",
        "sent_on": None,
        "received_on": None,
        "status": "pending",
        "days_left": 7,
        "days_overdue": 0,
    }
    assert client.get("/api/settlements").json() == [created]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"amount": "0"}, "more than 0"),
        ({"amount": "-5.00"}, "more than 0"),
        ({"amount": "1.005"}, "two decimals"),
        ({"to_member_id": 2}, "themselves"),  # Ben (id 2) pays Ben
        ({"to_member_id": 99}, "no member 99"),
    ],
)
def test_wrong_settlements_are_an_error(client, ana_and_ben, change, message):
    ana, ben = ana_and_ben
    response = client.post("/api/settlements", json={**settlement(ben, ana), **change})
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_a_wrong_date_format_is_422(client, ana_and_ben):
    ana, ben = ana_and_ben
    data = settlement(ben, ana, due_date="10/12/2026")
    assert client.post("/api/settlements", json=data).status_code == 422


def test_read_one_settlement(client, ana_and_ben):
    ana, ben = ana_and_ben
    created = create(client, settlement(ben, ana))
    assert client.get(f"/api/settlements/{created['id']}").json() == created
    assert client.get("/api/settlements/99").status_code == 404


# Sent and received -------------------------------------------------------------


def test_sent_then_received(client, ana_and_ben):
    ana, ben = ana_and_ben
    url = f"/api/settlements/{create(client, settlement(ben, ana))['id']}"

    sent = client.post(f"{url}/sent", json={"date": "2026-12-01"}).json()
    assert sent["status"] == "sent"
    assert sent["days_left"] == 7  # sending is not enough: it counts when it arrives

    received = client.post(f"{url}/received", json={"date": "2026-12-02"}).json()
    assert received["status"] == "received"
    assert received["sent_on"] == "2026-12-01"
    assert received["days_left"] is None
    assert received["days_overdue"] is None


def test_received_without_being_sent(client, ana_and_ben):
    # Business rule: what matters is that the money arrives (for example, cash).
    ana, ben = ana_and_ben
    url = f"/api/settlements/{create(client, settlement(ben, ana))['id']}"
    response = client.post(f"{url}/received", json={"date": "2026-12-02"})
    assert response.status_code == 200
    assert response.json()["status"] == "received"
    assert response.json()["sent_on"] is None


@pytest.mark.parametrize(
    ("steps", "message"),
    [
        ([("sent", "2026-12-04")], "future"),
        ([("received", "2026-12-04")], "future"),
        ([("sent", "2026-12-02"), ("received", "2026-12-01")], "before it was sent"),
        ([("sent", "2026-12-01"), ("sent", "2026-12-02")], "already marked as sent"),
        (
            [("received", "2026-12-01"), ("received", "2026-12-02")],
            "already marked as received",
        ),
        ([("received", "2026-12-01"), ("sent", "2026-12-01")], "already received"),
    ],
)
def test_wrong_marks_are_an_error(client, ana_and_ben, steps, message):
    ana, ben = ana_and_ben
    url = f"/api/settlements/{create(client, settlement(ben, ana))['id']}"
    *first_steps, (last_action, last_date) = steps
    for action, day in first_steps:
        response = client.post(f"{url}/{action}", json={"date": day})
        assert response.status_code == 200
    response = client.post(f"{url}/{last_action}", json={"date": last_date})
    assert response.status_code == 400
    assert message in response.json()["detail"]


# Change ------------------------------------------------------------------------


def test_change_a_pending_settlement(client, ana_and_ben):
    ana, ben = ana_and_ben
    url = f"/api/settlements/{create(client, settlement(ben, ana))['id']}"
    changed = settlement(ben, ana, amount="25.00", due_date="2026-12-20")

    response = client.put(url, json=changed)

    assert response.status_code == 200
    body = response.json()
    assert body["amount"] == "25.00"
    assert body["due_date"] == "2026-12-20"
    assert body["status"] == "pending"
    assert body["days_left"] == 17  # from 3 to 20 December
    assert client.get(url).json() == body  # it was saved


def test_change_with_a_wrong_amount_changes_nothing(client, ana_and_ben):
    ana, ben = ana_and_ben
    created = create(client, settlement(ben, ana))
    url = f"/api/settlements/{created['id']}"

    response = client.put(url, json=settlement(ben, ana, amount="0"))

    assert response.status_code == 400
    assert response.json()["detail"] == "the amount must be more than 0"
    assert client.get(url).json() == created


def test_cannot_change_a_settlement_that_was_sent(client, ana_and_ben):
    ana, ben = ana_and_ben
    url = f"/api/settlements/{create(client, settlement(ben, ana))['id']}"
    client.post(f"{url}/sent", json={"date": "2026-12-01"})

    response = client.put(url, json=settlement(ben, ana, amount="25.00"))

    assert response.status_code == 400
    assert response.json()["detail"] == "only a pending settlement can be changed"
    assert client.get(url).json()["amount"] == "10.00"  # it didn't change


def test_change_a_settlement_that_does_not_exist(client, ana_and_ben):
    ana, ben = ana_and_ben
    response = client.put("/api/settlements/99", json=settlement(ben, ana))
    assert response.status_code == 404


# Delete ------------------------------------------------------------------------


def test_delete_a_pending_settlement(client, ana_and_ben):
    ana, ben = ana_and_ben
    url = f"/api/settlements/{create(client, settlement(ben, ana))['id']}"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


def test_cannot_delete_a_settlement_that_was_sent(client, ana_and_ben):
    ana, ben = ana_and_ben
    url = f"/api/settlements/{create(client, settlement(ben, ana))['id']}"
    client.post(f"{url}/sent", json={"date": "2026-12-01"})
    response = client.delete(url)
    assert response.status_code == 400
    assert client.get(url).status_code == 200  # it is still there


def test_delete_a_settlement_that_does_not_exist(client):
    assert client.delete("/api/settlements/99").status_code == 404


# Overdue payments --------------------------------------------------------------


def test_no_overdue_settlements(client):
    assert client.get("/api/settlements/overdue").json() == []


def test_overdue_settlements_most_late_first(client, ana_and_ben):
    ana, ben = ana_and_ben
    one_day = create(client, settlement(ben, ana, due_date="2026-12-02"))
    create(client, settlement(ben, ana, due_date="2026-12-03"))  # due today
    create(client, settlement(ben, ana, due_date="2026-12-10"))  # not due yet
    ten_days = create(client, settlement(ben, ana, due_date="2026-11-23"))
    received = create(client, settlement(ben, ana, due_date="2026-11-01"))
    client.post(
        f"/api/settlements/{received['id']}/received", json={"date": "2026-11-30"}
    )

    overdue = client.get("/api/settlements/overdue").json()
    assert [(s["id"], s["days_overdue"]) for s in overdue] == [
        (ten_days["id"], 10),
        (one_day["id"], 1),
    ]


# --- GET /settlements: the web page -----------------------------------------


def test_the_settlements_page(client):
    response = client.get("/settlements")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<h1>Settlements</h1>" in response.text
