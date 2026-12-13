"""What the API sends for the dashboard."""

import datetime
from decimal import Decimal

from pydantic import BaseModel


class MemberBalance(BaseModel):
    """What one member is owed (+) or owes (-), with their name."""

    member_id: int
    name: str
    balance: Decimal


class DashboardOut(BaseModel):
    """The summary of the flat in one month, taken from every module."""

    month: str  # "YYYY-MM", the month of today
    members_living: int  # Members: who lived in the flat at least one day
    spent: Decimal  # Expenses: what the flat spent this month
    bills: Decimal  # Bills: the bills whose period starts this month
    pot_balance: Decimal  # Pot: the money in the pot now
    pot_run_out_date: datetime.date | None  # Pot: when it runs out, if it does
    pot_runs_out_soon: bool  # Pot: True if it lasts 7 days or less
    budgets_at_risk: list[str]  # Budgets: categories spending too fast or over
    balances: list[MemberBalance]  # Settlements: who owes whom
    overdue: int  # Settlements: how many payments are late
