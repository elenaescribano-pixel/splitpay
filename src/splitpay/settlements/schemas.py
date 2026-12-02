"""What the API receives and sends for settlements, balances and the payment plan."""

import datetime
from decimal import Decimal

from pydantic import BaseModel


class NewSettlement(BaseModel):
    """The data someone sends to create or change a settlement."""

    from_member_id: int
    to_member_id: int
    amount: Decimal
    due_date: datetime.date
    paid_on: datetime.date | None = None


class SettlementOut(NewSettlement):
    """A settlement as the API sends it back: the same data, plus its id."""

    id: int


class OverdueSettlement(SettlementOut):
    """An unpaid settlement whose due date has passed, and by how many days."""

    days_overdue: int


class MemberBalance(BaseModel):
    """Where a member stands with the rest of the flat.

    balance = paid - share + settlements sent - settlements received
    Positive: the others owe them money. Negative: they owe money.
    """

    member_id: int
    name: str
    paid: Decimal  # what they paid for shared expenses
    share: Decimal  # their fair part of those expenses
    balance: Decimal


class Transfer(BaseModel):
    """One payment of the plan: who pays whom, and how much."""

    from_member_id: int
    to_member_id: int
    amount: Decimal


class PlanRequest(BaseModel):
    """The data someone sends to save the payment plan as settlements."""

    due_date: datetime.date
