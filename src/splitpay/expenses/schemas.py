"""What the API receives and sends for an expense (like NewTransaction in the lab)."""

import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from splitpay.categories import Category


class Percentage(BaseModel):
    """The part of an expense that one member pays, in a "percent" split."""

    member_id: int  # who
    percent: Decimal  # how much, for example "25" or "33.33"


class NewExpense(BaseModel):
    """The data someone sends to create an expense."""

    date: datetime.date
    description: str = Field(min_length=1, max_length=200)
    category: Category
    amount: Decimal
    paid_by_id: int

    # How to split it. Literal means only these two texts are valid: anything
    # else gives a 422. If it isn't sent, it is "equal", like before.
    split: Literal["equal", "percent"] = "equal"

    # Only for a "percent" split, for example
    # [{"member_id": 1, "percent": "50"}, {"member_id": 2, "percent": "50"}].
    # If it isn't sent, it is an empty list.
    percentages: list[Percentage] = []


class ExpenseOut(NewExpense):
    """An expense as the API sends it back: the same data, plus its id."""

    id: int


class ShareOut(BaseModel):
    """How much of one expense a member has to pay."""

    member_id: int  # who
    amount: Decimal  # how much, in euros, for example "3.34"
