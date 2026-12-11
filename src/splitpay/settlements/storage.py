"""Reading and writing settlements in the database, and checking their rules.

The API calls these functions: all the SQL of the settlements module lives here.
"""

import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.bills import storage as bills_storage
from splitpay.expenses import storage as expenses_storage
from splitpay.members.models import Member
from splitpay.pot import storage as pot_storage
from splitpay.settlements.models import Settlement
from splitpay.settlements.schemas import NewSettlement, SettlementOut
from splitpay.settlements.transfers import minimum_transfers

# ---------------------------------------------------------------------------
# Create, read, change and delete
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


def update_settlement(
    session: Session, settlement: Settlement, new: NewSettlement
) -> Settlement:
    """Changes a settlement, only while it is pending.

    The whole settlement is sent again, like when it is created, with the same
    rules. If something is wrong, nothing is changed.
    """
    if settlement.sent_on is not None or settlement.received_on is not None:
        raise ValueError("only a pending settlement can be changed")
    check_rules(session, new)
    settlement.from_member_id = new.from_member_id
    settlement.to_member_id = new.to_member_id
    settlement.amount = new.amount
    settlement.due_date = new.due_date
    session.commit()
    session.refresh(settlement)
    return settlement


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


# ---------------------------------------------------------------------------
# The calculation: status, days left, days overdue and overdue payments
# ---------------------------------------------------------------------------


def status(settlement: Settlement) -> str:
    """pending: nothing yet. sent: the payer sent it. received: the money arrived."""
    if settlement.received_on is not None:
        return "received"
    if settlement.sent_on is not None:
        return "sent"
    return "pending"


def days_left(settlement: Settlement, today: datetime.date) -> int | None:
    """Days until the due date (0 if it has passed). None once received."""
    if settlement.received_on is not None:
        return None
    return max((settlement.due_date - today).days, 0)


def days_overdue(settlement: Settlement, today: datetime.date) -> int | None:
    """Days past the due date (0 if not due yet). None once received.

    Business rule: what counts is the day the money arrives, not the day it is
    sent. So a settlement that was sent but not received can be overdue.
    """
    if settlement.received_on is not None:
        return None
    return max((today - settlement.due_date).days, 0)


def to_out(settlement: Settlement, today: datetime.date) -> SettlementOut:
    """A settlement as the API sends it back, with its status calculated for today."""
    return SettlementOut(
        id=settlement.id,
        from_member_id=settlement.from_member_id,
        to_member_id=settlement.to_member_id,
        amount=settlement.amount,
        due_date=settlement.due_date,
        sent_on=settlement.sent_on,
        received_on=settlement.received_on,
        status=status(settlement),
        days_left=days_left(settlement, today),
        days_overdue=days_overdue(settlement, today),
    )


def overdue_settlements(session: Session, today: datetime.date) -> list[SettlementOut]:
    """The settlements not received by their due date, the most late first."""
    late = [
        to_out(settlement, today)
        for settlement in load_settlements(session)
        if days_overdue(settlement, today)
    ]
    return sorted(late, key=lambda s: s.days_overdue, reverse=True)


# ---------------------------------------------------------------------------
# Balances: who is owed money (+) and who owes money (-)
# ---------------------------------------------------------------------------
def balances(session: Session) -> dict[int, Decimal]:
    """What each member is owed (+) or owes (-) today: {member id: euros}.

    balance = what they paid - their share, in Expenses, Bills and the Pot, plus
    the settlements already received. The balances always add up to 0.
    """
    totals = {member.id: Decimal("0.00") for member in session.scalars(select(Member))}

    # What each member paid: their expenses, bills and deposits into the pot.
    for expense in expenses_storage.load_expenses(session):
        totals[expense.paid_by_id] += expense.amount
    for bill in bills_storage.load_bills(session):
        totals[bill.paid_by_id] += bill.amount
    for member_id, amount in pot_storage.deposits(session).items():
        totals[member_id] += amount

    # Minus what each member had to pay: their shares (shares() of each module).
    for shares in (
        expenses_storage.shares(session),
        bills_storage.shares(session),
        pot_storage.shares(session),
    ):
        for member_id, amount in shares.items():
            totals[member_id] -= amount

    # A settlement only counts once the money was received.
    for settlement in load_settlements(session):
        if settlement.received_on is not None:
            add_settlement_to(totals, settlement)
    return totals


def balances_to_plan(session: Session) -> dict[int, Decimal]:
    """The balances that new transfers still have to settle.

    Like balances(), but the settlements not received yet also count: they are
    already planned, so the new transfers don't ask for that money twice.
    """
    totals = balances(session)
    for settlement in load_settlements(session):
        if settlement.received_on is None:
            add_settlement_to(totals, settlement)
    return totals


def add_settlement_to(totals: dict[int, Decimal], settlement: Settlement) -> None:
    """Counts a settlement: the payer has paid more, the receiver is owed less."""
    totals[settlement.from_member_id] += settlement.amount
    totals[settlement.to_member_id] -= settlement.amount


# ---------------------------------------------------------------------------
# Minimum transfers: the settlements that leave everybody even
# ---------------------------------------------------------------------------
def create_transfers(
    session: Session, due_date: datetime.date, today: datetime.date
) -> list[Settlement]:
    """Saves the minimum transfers as pending settlements, and returns them.

    They settle balances_to_plan(): the settlements already planned are not
    asked for again. The user chooses the due date; it can't be in the past.
    If everybody is even, nothing is created and the list is empty.
    """
    if due_date < today:
        raise ValueError("the due date can't be in the past")

    created = []
    for transfer in minimum_transfers(balances_to_plan(session)):
        new = NewSettlement(
            from_member_id=transfer.from_member_id,
            to_member_id=transfer.to_member_id,
            amount=transfer.amount,
            due_date=due_date,
        )
        created.append(add_settlement(session, new))
    return created
