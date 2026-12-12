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


class Item(BaseModel):
    """One thing bought in an expense, in an "item" split."""

    description: str = Field(min_length=1, max_length=200)  # what, e.g. "Wine"
    price: Decimal  # how much it cost, for example "24.00"
    member_ids: list[int]  # who uses it, for example [1, 2]


class NewExpense(BaseModel):
    """The data someone sends to create an expense."""

    date: datetime.date
    description: str = Field(min_length=1, max_length=200)
    category: Category
    amount: Decimal
    paid_by_id: int

    # How to split it. Literal means only these three texts are valid: anything
    # else gives a 422. If it isn't sent, it is "equal", like before.
    split: Literal["equal", "percent", "item"] = "equal"

    # Only for a "percent" split, for example
    # [{"member_id": 1, "percent": "50"}, {"member_id": 2, "percent": "50"}].
    # If it isn't sent, it is an empty list.
    percentages: list[Percentage] = []

    # Only for an "item" split, for example
    # [{"description": "Wine", "price": "24.00", "member_ids": [1, 2]}].
    # If it isn't sent, it is an empty list.
    items: list[Item] = []


class ExpenseOut(NewExpense):
    """An expense as the API sends it back: the same data, plus its id."""

    id: int


class ShareOut(BaseModel):
    """How much of one expense a member has to pay."""

    member_id: int  # who
    amount: Decimal  # how much, in euros, for example "3.34"
