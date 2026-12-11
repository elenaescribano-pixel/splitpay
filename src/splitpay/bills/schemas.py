"""Pydantic schemas for creating and returning bills."""

import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

BillCategory = Literal["electricity", "water", "internet", "rent"]


class NewBill(BaseModel):
    """Information required to create a household bill."""

    category: BillCategory
    description: str = Field(min_length=1, max_length=200)
    amount: Decimal
    period_start: datetime.date
    period_end: datetime.date
    paid_by_id: int


class BillOut(NewBill):
    """A stored bill, including its database ID."""

    id: int


class ShareOut(BaseModel):
    """How much of one bill each member has to pay."""

    member_id: int
    amount: Decimal
