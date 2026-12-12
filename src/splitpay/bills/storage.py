"""Database operations for household bills."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.bills.models import Bill
from splitpay.bills.schemas import NewBill
from splitpay.members.models import Member


def check_rules(session: Session, new: NewBill) -> None:
    """Validate the information used to create or update a bill."""
    if new.amount <= 0:
        raise ValueError("the amount must be more than 0")

    if new.amount != round(new.amount, 2):
        raise ValueError(f"{new.amount} has more than two decimals")

    if new.period_end < new.period_start:
        raise ValueError("period_end cannot be before period_start")

    if session.get(Member, new.paid_by_id) is None:
        raise ValueError(f"there is no member {new.paid_by_id}")


def add_bill(session: Session, new: NewBill) -> Bill:
    """Save a new household bill and return it with its database ID."""

    check_rules(session, new)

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


def get_bill(session: Session, bill_id: int) -> Bill | None:
    """Return one bill by ID, or None if it does not exist."""
    return session.get(Bill, bill_id)


def update_bill(session: Session, bill_id: int, new: NewBill) -> Bill | None:
    """Replace an existing bill's information."""
    bill = get_bill(session, bill_id)

    if bill is None:
        return None

    check_rules(session, new)

    bill.category = new.category
    bill.description = new.description
    bill.amount = new.amount
    bill.period_start = new.period_start
    bill.period_end = new.period_end
    bill.paid_by_id = new.paid_by_id

    session.commit()
    session.refresh(bill)

    return bill


def delete_bill(session: Session, bill_id: int) -> bool:
    """Delete a bill, returning False if it does not exist."""
    bill = get_bill(session, bill_id)

    if bill is None:
        return False

    session.delete(bill)
    session.commit()

    return True


def days_during_bill(member: Member, bill: Bill) -> int:
    """Count days the member lived in the flat during a bill's period."""
    start = max(member.move_in, bill.period_start)

    end = (
        bill.period_end
        if member.move_out is None
        else min(member.move_out, bill.period_end)
    )

    if end < start:
        return 0

    return (end - start).days + 1


def bill_shares(session: Session, bill: Bill) -> dict[int, Decimal]:
    """Split one bill by days lived, with exact cent rounding."""
    members = list(session.scalars(select(Member).order_by(Member.id)))

    weights = {member.id: days_during_bill(member, bill) for member in members}

    weights = {member_id: days for member_id, days in weights.items() if days > 0}

    if not weights:
        return {bill.paid_by_id: bill.amount}

    total_cents = int(bill.amount * 100)
    total_days = sum(weights.values())

    cents = {
        member_id: (total_cents * days) // total_days
        for member_id, days in weights.items()
    }

    remaining = total_cents - sum(cents.values())

    order = sorted(
        weights,
        key=lambda member_id: (
            -((total_cents * weights[member_id]) % total_days),
            member_id,
        ),
    )

    for member_id in order[:remaining]:
        cents[member_id] += 1

    return {
        member_id: Decimal(amount) / Decimal("100")
        for member_id, amount in cents.items()
    }


def shares(session: Session) -> dict[int, Decimal]:
    """Return each member's total share of all household bills."""
    members = list(session.scalars(select(Member)))

    totals = {member.id: Decimal("0.00") for member in members}

    for bill in load_bills(session):
        for member_id, amount in bill_shares(session, bill).items():
            totals[member_id] += amount

    return totals
