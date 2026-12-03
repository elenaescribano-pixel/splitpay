"""Tests for the status of a settlement, and the days left and overdue.

They don't use the database: the settlements only live in memory.
"""

from datetime import date
from decimal import Decimal

import pytest

from splitpay.settlements import storage
from splitpay.settlements.models import Settlement

TODAY = date(2026, 12, 3)


def settlement(due_date, sent_on=None, received_on=None):
    """A settlement in memory: Ben owes Ana 10 euros."""
    return Settlement(
        from_member_id=2,
        to_member_id=1,
        amount=Decimal("10.00"),
        due_date=due_date,
        sent_on=sent_on,
        received_on=received_on,
    )


@pytest.mark.parametrize(
    ("due_date", "left", "overdue"),
    [
        (date(2026, 12, 10), 7, 0),  # not due yet
        (date(2026, 12, 1), 0, 2),  # two days late
        (date(2026, 12, 3), 0, 0),  # due today: the last day, so not late yet
    ],
)
def test_days_left_and_overdue(due_date, left, overdue):
    pending = settlement(due_date)
    assert storage.days_left(pending, TODAY) == left
    assert storage.days_overdue(pending, TODAY) == overdue


def test_status_pending():
    assert storage.status(settlement(date(2026, 12, 10))) == "pending"


def test_status_sent():
    sent = settlement(date(2026, 12, 10), sent_on=date(2026, 12, 2))
    assert storage.status(sent) == "sent"


def test_status_received_wins_over_sent():
    received = settlement(
        date(2026, 12, 10), sent_on=date(2026, 12, 1), received_on=date(2026, 12, 2)
    )
    assert storage.status(received) == "received"


def test_a_sent_settlement_can_still_be_overdue():
    # Business rule: what counts is the day the money arrives, not the day it is sent.
    sent = settlement(date(2026, 12, 1), sent_on=date(2026, 11, 30))
    assert storage.days_overdue(sent, TODAY) == 2


def test_a_received_settlement_has_no_days():
    received = settlement(date(2026, 12, 1), received_on=date(2026, 12, 2))
    assert storage.days_left(received, TODAY) is None
    assert storage.days_overdue(received, TODAY) is None
