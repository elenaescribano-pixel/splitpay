"""Reading and writing expenses in the database (like storage.py in the lab).

The API calls these functions: all the SQL of the expenses module lives here.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.expenses.models import Expense
from splitpay.expenses.schemas import NewExpense
from splitpay.members.models import Member


def add_expense(session: Session, new: NewExpense) -> Expense:
    """Saves a new expense and returns it, with the id the database gave it.

    Raises ValueError if the expense breaks a rule.
    """
    if new.amount <= 0:
        raise ValueError("the amount must be more than 0")
    if new.amount != round(new.amount, 2):
        raise ValueError(f"{new.amount} has more than two decimals")
    if session.get(Member, new.paid_by_id) is None:
        raise ValueError(f"there is no member {new.paid_by_id}")

    expense = Expense(
        date=new.date,
        description=new.description,
        category=new.category,
        amount=new.amount,
        paid_by_id=new.paid_by_id,
    )
    session.add(expense)
    session.commit()
    session.refresh(expense)  # reads it again, now with its id
    return expense


def load_expenses(session: Session) -> list[Expense]:
    """All the expenses, the most recent first."""
    query = select(Expense).order_by(Expense.date.desc(), Expense.id.desc())
    return list(session.scalars(query))
