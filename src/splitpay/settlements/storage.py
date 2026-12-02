"""Reading and writing settlements, and the settle-up calculations.

The API calls these functions: all the SQL of the settlements module lives here.
The first part has pure calculations (no database), so they are easy to test.
"""

import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.expenses.models import Expense
from splitpay.members.models import Member
from splitpay.settlements.models import Settlement
from splitpay.settlements.schemas import (
    MemberBalance,
    NewSettlement,
    OverdueSettlement,
    SettlementOut,
    Transfer,
)

ZERO = Decimal("0.00")

# ---------------------------------------------------------------------------
# Pure calculations: they don't use the database
# ---------------------------------------------------------------------------


def split_equally(amount: Decimal, member_ids: list[int]) -> dict[int, Decimal]:
    """Splits an amount between members, to the cent, with nothing lost.

    The cents that don't divide exactly go one each to the first members:
    10.00 between 3 is 3.34, 3.33 and 3.33 (they add up to 10.00 again).
    """
    if not member_ids:
        raise ValueError("there is nobody to split the amount between")
    cents = int(amount * 100)
    each, left_over = divmod(cents, len(member_ids))
    return {
        member_id: Decimal(each + (1 if position < left_over else 0)).scaleb(-2)
        for position, member_id in enumerate(sorted(member_ids))
    }


def lived_there_on(member: Member, day: datetime.date) -> bool:
    """True if the member lived in the flat that day (move-in and move-out count)."""
    if day < member.move_in:
        return False
    return member.move_out is None or day <= member.move_out


def minimum_transfers(balances: dict[int, Decimal]) -> list[Transfer]:
    """The payments that bring every balance to 0, with as few transfers as possible.

    Each step, the member who owes the most pays the member who is owed the most,
    as much as possible. Each step brings at least one balance to 0, so with n
    members there are never more than n - 1 transfers.
    """
    if sum(balances.values(), ZERO) != 0:
        raise ValueError("the balances don't add up to 0")

    left = {member: balance for member, balance in balances.items() if balance != 0}
    transfers = []
    while left:
        # The biggest creditor and the biggest debtor. If two are equal, the
        # lowest id goes first, so the plan is always the same for the same data.
        creditor = max(left, key=lambda member: (left[member], -member))
        debtor = min(left, key=lambda member: (left[member], member))
        amount = min(left[creditor], -left[debtor])

        transfers.append(
            Transfer(from_member_id=debtor, to_member_id=creditor, amount=amount)
        )
        left[creditor] -= amount
        left[debtor] += amount
        left = {member: balance for member, balance in left.items() if balance != 0}
    return transfers


def days_overdue(settlement: Settlement, today: datetime.date) -> int:
    """How many days late an unpaid settlement is. 0 if paid or not due yet."""
    if settlement.paid_on is not None or today <= settlement.due_date:
        return 0
    return (today - settlement.due_date).days


# ---------------------------------------------------------------------------
# Calculations with the database: balances, plan and overdue payments
# ---------------------------------------------------------------------------


def member_balances(
    session: Session, count_pending: bool = False
) -> list[MemberBalance]:
    """Where each member stands: what they paid, their share and their balance.

    Each expense is split equally between the members who lived in the flat on
    the day of the expense. Paid settlements move money from the payer to the
    receiver. With count_pending=True, unpaid settlements count as if they were
    already paid: that is what is left to plan.
    """
    members = list(session.scalars(select(Member).order_by(Member.id)))
    paid = {member.id: ZERO for member in members}
    share = {member.id: ZERO for member in members}
    moved = {member.id: ZERO for member in members}  # settlements sent - received

    for expense in session.scalars(select(Expense)):
        paid[expense.paid_by_id] += expense.amount
        present = [m.id for m in members if lived_there_on(m, expense.date)]
        # If nobody lived there that day, the payer keeps the whole cost.
        for member_id, part in split_equally(
            expense.amount, present or [expense.paid_by_id]
        ).items():
            share[member_id] += part

    for settlement in session.scalars(select(Settlement)):
        if settlement.paid_on is not None or count_pending:
            moved[settlement.from_member_id] += settlement.amount
            moved[settlement.to_member_id] -= settlement.amount

    return [
        MemberBalance(
            member_id=member.id,
            name=member.name,
            paid=paid[member.id],
            share=share[member.id],
            balance=paid[member.id] - share[member.id] + moved[member.id],
        )
        for member in members
    ]


def payment_plan(session: Session) -> list[Transfer]:
    """The minimum transfers to settle up what no settlement covers yet."""
    balances = member_balances(session, count_pending=True)
    return minimum_transfers({b.member_id: b.balance for b in balances})


def save_plan(session: Session, due_date: datetime.date) -> list[Settlement]:
    """Saves the payment plan as pending settlements, all due on due_date.

    Saving it twice doesn't duplicate anything: the second time, the pending
    settlements already cover every balance, so the plan is empty.
    """
    settlements = [
        Settlement(
            from_member_id=transfer.from_member_id,
            to_member_id=transfer.to_member_id,
            amount=transfer.amount,
            due_date=due_date,
            paid_on=None,
        )
        for transfer in payment_plan(session)
    ]
    session.add_all(settlements)
    session.commit()
    for settlement in settlements:
        session.refresh(settlement)  # reads it again, now with its id
    return settlements


def overdue_settlements(
    session: Session, today: datetime.date
) -> list[OverdueSettlement]:
    """The unpaid settlements whose due date has passed, the most late first."""
    query = select(Settlement).where(
        Settlement.paid_on.is_(None), Settlement.due_date < today
    )
    return [
        OverdueSettlement(
            **SettlementOut.model_validate(s, from_attributes=True).model_dump(),
            days_overdue=days_overdue(s, today),
        )
        for s in session.scalars(query.order_by(Settlement.due_date, Settlement.id))
    ]


# ---------------------------------------------------------------------------
# Create, read, update and delete
# ---------------------------------------------------------------------------


def check_rules(session: Session, new: NewSettlement) -> None:
    """Raises ValueError if the settlement breaks a rule."""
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
    """Saves a new settlement and returns it, with the id the database gave it."""
    check_rules(session, new)
    settlement = Settlement(**new.model_dump())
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
    """Replaces the data of a settlement, for example to mark it as paid."""
    check_rules(session, new)
    for field, value in new.model_dump().items():
        setattr(settlement, field, value)
    session.commit()
    session.refresh(settlement)
    return settlement


def delete_settlement(session: Session, settlement: Settlement) -> None:
    """Deletes a settlement."""
    session.delete(settlement)
    session.commit()
