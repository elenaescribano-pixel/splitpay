"""Reading and writing expenses in the database (like storage.py in the lab).

The API calls these functions: all the SQL of the expenses module lives here.
"""

import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.expenses.models import Expense
from splitpay.expenses.schemas import NewExpense
from splitpay.expenses.splits import lived_there_on, split_equally
from splitpay.members.models import Member


def check_rules(session: Session, new: NewExpense) -> None:
    """Raises ValueError if the expense breaks a rule.

    Adding and changing an expense follow the same rules, so both call this.
    """
    # Rule 1: an expense can't be 0 or negative.
    if new.amount <= 0:
        raise ValueError("the amount must be more than 0")

    # Rule 2: money has cents, not fractions of a cent (12.505 is not valid).
    # round(12.505, 2) gives 12.50, which is different from 12.505, so it fails.
    if new.amount != round(new.amount, 2):
        raise ValueError(f"{new.amount} has more than two decimals")

    # Rule 3: the member who paid must exist.
    # session.get looks for the member with that id, and gives None if there isn't one.
    payer = session.get(Member, new.paid_by_id)
    if payer is None:
        raise ValueError(f"there is no member {new.paid_by_id}")

    # Rule 4: the member who paid must have lived in the flat on that day.
    # Otherwise they would pay for a flat they weren't living in.
    if not lived_there_on(payer, new.date):
        raise ValueError(
            f"member {new.paid_by_id} didn't live in the flat on {new.date}"
        )


def add_expense(session: Session, new: NewExpense) -> Expense:
    """Saves a new expense and returns it, with the id the database gave it.

    Raises ValueError if the expense breaks a rule.
    """
    # First we check the rules. If one fails, the function stops here.
    check_rules(session, new)

    # We create the expense with the data that arrived. It has no id yet.
    expense = Expense(
        date=new.date,
        description=new.description,
        category=new.category,
        amount=new.amount,
        paid_by_id=new.paid_by_id,
    )
    session.add(expense)  # marks it to be saved (like putting it in the cart)
    session.commit()  # saves it for real in the database (like paying)
    session.refresh(expense)  # reads it again, now with its id
    return expense


def load_expenses(session: Session) -> list[Expense]:
    """All the expenses, the most recent first."""
    # Like SELECT * FROM expenses ORDER BY date DESC, id DESC.
    # desc() = descending: the newest first. If two have the same date, the
    # one with the bigger id (added later) goes first.
    query = select(Expense).order_by(Expense.date.desc(), Expense.id.desc())
    # session.scalars runs the query and gives the expenses; list() makes a list.
    return list(session.scalars(query))


def get_expense(session: Session, expense_id: int) -> Expense | None:
    """The expense with this id, or None if there is none."""
    # session.get looks for a row by its id (its primary key).
    return session.get(Expense, expense_id)


def update_expense(
    session: Session, expense_id: int, new: NewExpense
) -> Expense | None:
    """Changes an expense: its old data is replaced by the new data.

    Returns the changed expense, or None if there is no expense with this id.
    Raises ValueError if the new data breaks a rule.
    """
    # 1. Find the expense. If it doesn't exist, return None (the API answers 404).
    expense = session.get(Expense, expense_id)
    if expense is None:
        return None

    # 2. Check that the new data follows the same rules as a new expense.
    check_rules(session, new)

    # 3. Change each field of the expense we already have.
    # We don't create a new one, so the database keeps the same id.
    expense.date = new.date
    expense.description = new.description
    expense.category = new.category
    expense.amount = new.amount
    expense.paid_by_id = new.paid_by_id

    # 4. Save the changes. No session.add() here: the session already knows this
    # expense, because it found it in step 1.
    session.commit()
    session.refresh(expense)  # reads it again from the database
    return expense


def delete_expense(session: Session, expense_id: int) -> bool:
    """Deletes the expense with this id. Returns False if there is none."""
    # Find the expense. If it doesn't exist, there is nothing to delete.
    expense = session.get(Expense, expense_id)
    if expense is None:
        return False  # the API answers 404

    session.delete(expense)  # marks it to be deleted
    session.commit()  # deletes it for real from the database
    return True


# ---------------------------------------------------------------------------
# The calculated result: how much of the expenses each member has to pay
# ---------------------------------------------------------------------------
# The shares are calculated every time they are asked for, not saved. So if an
# expense is changed or deleted, the shares are right straight away.


def members_living_there(session: Session, day: datetime.date) -> list[Member]:
    """The members who lived in the flat on that day, in order of id."""
    # We load all the members and keep the ones who lived there that day.
    all_members = session.scalars(select(Member).order_by(Member.id))
    return [member for member in all_members if lived_there_on(member, day)]


def expense_shares(session: Session, expense: Expense) -> dict[int, Decimal]:
    """How much of one expense each member has to pay: {member id: euros}.

    The expense is split equally between the members who lived in the flat on
    the day of the expense. The shares add up to the amount, to the cent.
    """
    # The ids of the members who lived there that day, for example [1, 2, 3].
    member_ids = [member.id for member in members_living_there(session, expense.date)]

    # The payer always lived there that day (rule 4 checks it). But if their
    # dates were changed later and nobody is left, the payer pays it all.
    if not member_ids:
        member_ids = [expense.paid_by_id]

    return split_equally(expense.amount, member_ids)


def shares(session: Session) -> dict[int, Decimal]:
    """The total share of all the expenses for each member: {member id: euros}.

    Settlements uses this to work out who owes whom. Every member appears, with
    0.00 if they don't have to pay anything.

    Example: Ana (1) paid 90.00 and Ben (2) paid 30.00, both split between Ana,
    Ben and Carla (3). Each one has to pay 40.00:
    {1: Decimal("40.00"), 2: Decimal("40.00"), 3: Decimal("40.00")}
    """
    # We start with 0.00 for every member.
    totals = {member.id: Decimal("0.00") for member in session.scalars(select(Member))}

    # For each expense, we add each member's share to their total.
    for expense in load_expenses(session):
        for member_id, amount in expense_shares(session, expense).items():
            totals[member_id] = totals[member_id] + amount
    return totals
