"""Database operations for household bills."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.bills.models import Bill
from splitpay.bills.schemas import NewBill
from splitpay.members.models import Member


def add_bill(session: Session, new: NewBill) -> Bill:
    """Save a new household bill and return it with its database ID."""

    if new.amount <= 0:
        raise ValueError("the amount must be more than 0")

    if new.amount != round(new.amount, 2):
        raise ValueError(f"{new.amount} has more than two decimals")

    if new.period_end < new.period_start:
        raise ValueError("period_end cannot be before period_start")

    if session.get(Member, new.paid_by_id) is None:
        raise ValueError(f"there is no member {new.paid_by_id}")

    bill = Bill(
        category=new.category,
        description=new.description,
        amount=new.amount,
        period_start=new.period_start,
        period_end=new.period_end,
        paid_by_id=new.paid_by_id,
    )

    session.add(bill)
    session.commit()
    session.refresh(bill)

    return bill


def load_bills(session: Session) -> list[Bill]:
    """Return all bills, with the most recent billing periods first."""

    query = select(Bill).order_by(
        Bill.period_start.desc(),
        Bill.id.desc(),
    )

    return list(session.scalars(query))
