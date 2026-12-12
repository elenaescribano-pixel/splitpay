"""Reading and writing budgets in the database (like storage.py in the lab).

The API calls these functions: all the SQL of the budgets module lives here.
"""

import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.budgets.models import Budget
from splitpay.budgets.progress import budget_progress
from splitpay.budgets.schemas import BudgetProgressOut, NewBudget
from splitpay.expenses import storage as expenses_storage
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


def spent_by_category(session: Session, month: str) -> dict[str, Decimal]:
    """What was spent in each category in a month, from the expenses.

    It uses load_expenses() of Expenses (the modules talk through their storage),
    and keeps the expenses whose date is in that month ("2026-12").
    """
    totals: dict[str, Decimal] = {}
    for expense in expenses_storage.load_expenses(session):
        if expense.date.strftime("%Y-%m") == month:
            totals[expense.category] = (
                totals.get(expense.category, Decimal("0.00")) + expense.amount
            )
    return totals


def progress_of_month(
    session: Session, month: str, today: datetime.date
) -> list[BudgetProgressOut]:
    """How every budget of a month is going today, by category."""
    spent = spent_by_category(session, month)
    query = select(Budget).where(Budget.month == month).order_by(Budget.category)
    result = []
    for budget in session.scalars(query):
        progress = budget_progress(
            budget.amount, spent.get(budget.category, Decimal("0.00")), month, today
        )
        result.append(
            BudgetProgressOut(
                id=budget.id,
                category=budget.category,
                month=budget.month,
                amount=budget.amount,
                created_by_id=budget.created_by_id,
                spent=progress.spent,
                percent_spent=progress.percent_spent,
                expected_by_now=progress.expected_by_now,
                forecast=progress.forecast,
                pace=progress.pace,
            )
        )
    return result


def get_budget(session: Session, budget_id: int) -> Budget | None:
    """The budget with this id, or None if there is none."""
    return session.get(Budget, budget_id)


def update_budget(session: Session, budget_id: int, new: NewBudget) -> Budget | None:
    """Changes a budget: its old data is replaced by the new data.

    Returns the changed budget, or None if there is no budget with this id.
    Raises ValueError if the new data breaks a rule. Then nothing is changed.
    """
    budget = session.get(Budget, budget_id)
    if budget is None:
        return None  # the API answers 404

    check_rules(session, new)
    # Another budget can't have the same category and month. This one can:
    # changing only the amount keeps its category and month.
    other = find_budget(session, new.category, new.month)
    if other is not None and other.id != budget.id:
        raise ValueError(f"there is already a budget for {new.category} in {new.month}")

    budget.category = new.category
    budget.month = new.month
    budget.amount = new.amount
    budget.created_by_id = new.created_by_id
    session.commit()
    session.refresh(budget)
    return budget


def delete_budget(session: Session, budget_id: int) -> bool:
    """Deletes a budget. Returns False if there is no budget with this id.

    Nothing else depends on a budget, so any budget can be deleted.
    """
    budget = session.get(Budget, budget_id)
    if budget is None:
        return False  # the API answers 404
    session.delete(budget)
    session.commit()
    return True
