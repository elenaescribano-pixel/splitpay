"""Builds the dashboard from the storage.py of every module.

The dashboard has no table of its own: it only reads the other modules, through
their plain Python functions, like Settlements does with shares(session).
"""

import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from splitpay.bills import storage as bills_storage
from splitpay.budgets import storage as budgets_storage
from splitpay.dashboard.schemas import DashboardOut, MemberBalance
from splitpay.expenses import storage as expenses_storage
from splitpay.members import storage as members_storage
from splitpay.pot import storage as pot_storage
from splitpay.settlements import storage as settlements_storage

# The paces of Budgets that mean "careful with this category".
AT_RISK = ("too_fast", "over")


def build_dashboard(session: Session, today: datetime.date) -> DashboardOut:
    """The summary of the flat in the month of today, from all the modules."""
    month = today.strftime("%Y-%m")  # for example "2026-12"

    # Members: how many lived in the flat at least one day this month.
    days = members_storage.days_per_member(session, today.year, today.month)
    members_living = sum(1 for member in days if member.days > 0)

    # Expenses: the total of the expenses whose date is in this month.
    spent = sum(
        (
            expense.amount
            for expense in expenses_storage.load_expenses(session)
            if expense.date.strftime("%Y-%m") == month
        ),
        Decimal("0.00"),
    )

    # Bills: the total of the bills whose period starts in this month.
    bills = sum(
        (
            bill.amount
            for bill in bills_storage.load_bills(session)
            if bill.period_start.strftime("%Y-%m") == month
        ),
        Decimal("0.00"),
    )

    # Pot: the balance and the prediction of when it runs out.
    pot = pot_storage.pot_balance(session, today)

    # Budgets: the categories of this month that go too fast or are over.
    budgets_at_risk = [
        budget.category
        for budget in budgets_storage.progress_of_month(session, month, today)
        if budget.pace in AT_RISK
    ]

    # Settlements: each member's balance, with their name, and the late payments.
    names = {member.member_id: member.name for member in days}
    balances = [
        MemberBalance(member_id=member_id, name=names[member_id], balance=amount)
        for member_id, amount in settlements_storage.balances(session).items()
    ]
    overdue = len(settlements_storage.overdue_settlements(session, today))

    return DashboardOut(
        month=month,
        members_living=members_living,
        spent=spent,
        bills=bills,
        pot_balance=pot.balance,
        pot_run_out_date=pot.run_out_date,
        pot_runs_out_soon=pot.runs_out_soon,
        budgets_at_risk=budgets_at_risk,
        balances=balances,
        overdue=overdue,
    )
