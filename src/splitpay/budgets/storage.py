"""Reading and writing budgets in the database (like storage.py in the lab).

The API calls these functions: all the SQL of the budgets module lives here.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.budgets.models import Budget
from splitpay.budgets.schemas import NewBudget
from splitpay.members.models import Member


def find_budget(session: Session, category: str, month: str) -> Budget | None:
    """The budget of a category in a month, or None if there isn't one."""
    query = select(Budget).where(Budget.category == category, Budget.month == month)
    return session.scalars(query).first()


def check_rules(session: Session, new: NewBudget) -> None:
    """Raises ValueError if the budget breaks a rule."""
    if new.amount <= 0:
        raise ValueError("the amount must be more than 0")
    if new.amount != round(new.amount, 2):
        raise ValueError(f"{new.amount} has more than two decimals")
    if session.get(Member, new.created_by_id) is None:
        raise ValueError(f"there is no member {new.created_by_id}")


def add_budget(session: Session, new: NewBudget) -> Budget:
    """Saves a new budget and returns it, with the id the database gave it.

    Raises ValueError if the budget breaks a rule, or if the category already
    has a budget for that month.
    """
    check_rules(session, new)
    if find_budget(session, new.category, new.month) is not None:
        raise ValueError(f"there is already a budget for {new.category} in {new.month}")

    budget = Budget(
        category=new.category,
        month=new.month,
        amount=new.amount,
        created_by_id=new.created_by_id,
    )
    session.add(budget)
    session.commit()
    session.refresh(budget)  # reads it again, now with its id
    return budget


def load_budgets(session: Session) -> list[Budget]:
    """All the budgets, the most recent month first, then by category."""
    query = select(Budget).order_by(Budget.month.desc(), Budget.category)
    return list(session.scalars(query))
