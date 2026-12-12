"""What the API receives and sends for a pot movement."""

import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class NewPotMovement(BaseModel):
    """The data someone sends to put money into the pot or take it out."""

    date: datetime.date
    description: str = Field(min_length=1, max_length=200)
    amount: Decimal
    member_id: int


class PotMovementOut(NewPotMovement):
    """A pot movement as the API sends it back: the same data, plus its id."""

    id: int


class PotBalanceOut(BaseModel):
    """The money in the pot now, and the prediction of when it runs out.

    status is "shrinking" (then run_out_date, daily_outflow and days_left have a
    value), "not_shrinking" (the pot isn't losing money, so it doesn't run out) or
    "not_enough_data" (less than 7 days of history, so we don't guess).
    runs_out_soon is the alert: True if the pot lasts 7 days or less.
    """

    balance: Decimal
    status: str
    run_out_date: datetime.date | None
    daily_outflow: Decimal | None  # what the pot loses each day, on average
    monthly_topups: Decimal | None  # what is put in each month, on average
    days_left: int | None  # the days from today until the pot runs out
    runs_out_soon: bool
