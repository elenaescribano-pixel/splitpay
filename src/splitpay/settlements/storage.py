"""Reading and writing settlements in the database, and checking their rules.

The API calls these functions: all the SQL of the settlements module lives here.
"""

import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.members.models import Member
from splitpay.settlements.models import Settlement
from splitpay.settlements.schemas import NewSettlement

# ---------------------------------------------------------------------------
# Create, read and delete
# ---------------------------------------------------------------------------


def check_rules(session: Session, new: NewSettlement) -> None:
    """Raises ValueError if a new settlement breaks a rule."""
    if new.amount <= 0:
        raise ValueError("the amount must be more than 0")
    if new.amount != round(new.amount, 2):
        raise ValueError(f"{new.amount} has more than two decimals")
    if new.from_member_id == new.to_member_id:
        raise ValueError("a member can't pay themselves")
    for member_id in (new.from_member_id, new.to_member_id):
        if session.get(Member, member_id) is None:
            raise ValueError(f"there is no member {member_id}")


def add_settlement(session: Session, new: NewSettlement) -> Settlement:
    """Saves a new pending settlement and returns it, with its id."""
    check_rules(session, new)
    settlement = Settlement(
        from_member_id=new.from_member_id,
        to_member_id=new.to_member_id,
        amount=new.amount,
        due_date=new.due_date,
    )
    session.add(settlement)
    session.commit()
    session.refresh(settlement)  # reads it again, now with its id
    return settlement


def load_settlements(session: Session) -> list[Settlement]:
    """All the settlements, the ones due first at the top."""
    query = select(Settlement).order_by(Settlement.due_date, Settlement.id)
    return list(session.scalars(query))


def get_settlement(session: Session, settlement_id: int) -> Settlement | None:
    """One settlement, or None if there is no settlement with that id."""
    return session.get(Settlement, settlement_id)


def delete_settlement(session: Session, settlement: Settlement) -> None:
    """Deletes a settlement, only while it is pending.

    Once money was sent or received, the record must stay, so that the
    balances and the history are still right.
    """
    if settlement.sent_on is not None or settlement.received_on is not None:
        raise ValueError("only a pending settlement can be deleted")
    session.delete(settlement)
    session.commit()


# ---------------------------------------------------------------------------
# Marking a settlement as sent or received
# ---------------------------------------------------------------------------


def mark_sent(
    session: Session, settlement: Settlement, day: datetime.date, today: datetime.date
) -> Settlement:
    """The payer says they sent the money on that day."""
    if day > today:
        raise ValueError("the date can't be in the future")
    if settlement.received_on is not None:
        raise ValueError("this settlement was already received")
    if settlement.sent_on is not None:
        raise ValueError("this settlement was already marked as sent")
    settlement.sent_on = day
    session.commit()
    session.refresh(settlement)
    return settlement


def mark_received(
    session: Session, settlement: Settlement, day: datetime.date, today: datetime.date
) -> Settlement:
    """The receiver says the money arrived on that day.

    Business rule: what matters is that the receiver gets the money. So it can be
    marked as received without being marked as sent first (for example, cash).
    Then sent_on stays empty: the receiver agrees with the day it arrived.
    """
    if day > today:
        raise ValueError("the date can't be in the future")
    if settlement.received_on is not None:
        raise ValueError("this settlement was already marked as received")
    if settlement.sent_on is not None and day < settlement.sent_on:
        raise ValueError("it can't be received before it was sent")
    settlement.received_on = day
    session.commit()
    session.refresh(settlement)
    return settlement