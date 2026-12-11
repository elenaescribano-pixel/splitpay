"""What the API receives and sends for an expense (like NewTransaction in the lab)."""

import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from splitpay.categories import Category


class NewExpense(BaseModel):
    """The data someone sends to create an expense."""

    date: datetime.date
    description: str = Field(min_length=1, max_length=200)
    category: Category
    amount: Decimal
    paid_by_id: int


class ExpenseOut(NewExpense):
    """An expense as the API sends it back: the same data, plus its id."""

    id: int


class ShareOut(BaseModel):
    """How much of one expense a member has to pay."""

    member_id: int  # who
    amount: Decimal  # how much, in euros, for example "3.34"
