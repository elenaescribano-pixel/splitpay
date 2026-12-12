"""Tests for the pot in Settlements: deposits() and shares() in pot/storage.py.

Every deposit counts as money its member paid for the flat, split equally
between the members who lived there that day. Money taken out doesn't count.
"""

from decimal import Decimal

from splitpay.pot import storage

# Ana and Ben live in the flat from September. Carla moves in on 15 November.
ANA = {"name": "Ana", "move_in": "2026-09-01"}
BEN = {"name": "Ben", "move_in": "2026-09-01"}
CARLA = {"name": "Carla", "move_in": "2026-11-15"}


def add_member(client, member):
    """Creates a member through the API and returns its id."""
    response = client.post("/api/members", json=member)
    assert response.status_code == 201
    return response.json()["id"]


def add_movement(client, day, amount, member_id):
    """Puts money into the pot (positive) or takes it out (negative)."""
    movement = {
        "date": day,
        "description": "test",
        "amount": amount,
        "member_id": member_id,
    }
    response = client.post("/api/pot", json=movement)
    assert response.status_code == 201


def flat_with_three_members(client):
    """Ana, Ben and Carla, with the same movements in every test.

    - 1 October: Ana puts in 30.00. Only Ana and Ben live there: 15.00 each.
    - 1 December: Ben puts in 10.00. The three live there: 3.34 + 3.33 + 3.33.
    - 5 December: Ana takes out 20.00 for toilet paper. It doesn't count.
    """
    ana = add_member(client, ANA)
    ben = add_member(client, BEN)
    carla = add_member(client, CARLA)
    add_movement(client, "2026-10-01", "30.00", ana)
    add_movement(client, "2026-12-01", "10.00", ben)
    add_movement(client, "2026-12-05", "-20.00", ana)
    return ana, ben, carla


def test_deposits_only_count_the_money_put_in(client, session):
    ana, ben, carla = flat_with_three_members(client)

    assert storage.deposits(session) == {
        ana: Decimal("30.00"),
        ben: Decimal("10.00"),
        carla: Decimal("0.00"),  # every member appears, even with nothing
    }


def test_each_deposit_is_split_between_the_members_living_there(client, session):
    ana, ben, carla = flat_with_three_members(client)

    assert storage.shares(session) == {
        ana: Decimal("18.34"),  # 15.00 + 3.34
        ben: Decimal("18.33"),  # 15.00 + 3.33
        carla: Decimal("3.33"),  # only the December deposit
    }


def test_what_was_put_in_is_split_to_the_cent(client, session):
    flat_with_three_members(client)

    deposits = storage.deposits(session)
    shares = storage.shares(session)

    assert sum(deposits.values()) == sum(shares.values()) == Decimal("40.00")


def test_an_empty_pot_gives_zeros(client, session):
    ana = add_member(client, ANA)

    assert storage.deposits(session) == {ana: Decimal("0.00")}
    assert storage.shares(session) == {ana: Decimal("0.00")}
