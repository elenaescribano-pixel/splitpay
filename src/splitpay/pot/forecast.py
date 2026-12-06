"""When will the pot run out? Only maths, no database (like splits.py in Expenses).

The method, in plain words:
1. Look at the last 30 days (today included). If the pot is newer than that, look
   only at the days after its first day: the money of the first day is the money
   the pot started with, not money that came in.
2. Add up the movements of those days: money put in minus money taken out.
3. If that total is 0 or more, the pot is not shrinking, so it doesn't run out.
4. If not, the pot loses (total / days) every day, on average. The balance lasts
   balance / that average days, rounded down.
"""

import datetime
from dataclasses import dataclass
from decimal import Decimal

from splitpay.pot.models import PotMovement

WINDOW_DAYS = 30  # how many days back we look
MIN_DAYS = 7  # with less history than this, we don't guess

SHRINKING = "shrinking"
NOT_SHRINKING = "not_shrinking"
NOT_ENOUGH_DATA = "not_enough_data"


@dataclass
class Forecast:
    """The prediction. run_out_date and daily_outflow are None if there is none."""

    status: str  # SHRINKING, NOT_SHRINKING or NOT_ENOUGH_DATA
    run_out_date: datetime.date | None = None
    daily_outflow: Decimal | None = None  # what the pot loses each day, on average


def predict_run_out(
    balance: Decimal, movements: list[PotMovement], today: datetime.date
) -> Forecast:
    """Predicts the day the pot runs out, from its movements until today."""
    # Movements after today haven't happened yet, so they don't count.
    past = [m for m in movements if m.date <= today]
    if not past:
        return Forecast(NOT_ENOUGH_DATA)

    first_day = min(m.date for m in past)
    start = today - datetime.timedelta(days=WINDOW_DAYS - 1)  # 30 days with today
    if first_day >= start:
        # The pot is newer than the window. Its first day is the starting money, so
        # we count from the next day (otherwise the first deposit would always
        # make the pot look like it is growing).
        start = first_day + datetime.timedelta(days=1)
    days = (today - start).days + 1
    if days < MIN_DAYS:
        return Forecast(NOT_ENOUGH_DATA)

    # Total of the movements inside the window: negative if the pot lost money.
    net = sum((m.amount for m in past if m.date >= start), Decimal("0.00"))
    if net >= 0:
        return Forecast(NOT_SHRINKING)

    lost = -net
    # // is the division that rounds down. balance / (lost / days) is the same as
    # balance * days / lost, but this way there is no rounding of the average.
    days_left = int(balance * days // lost)
    daily_outflow = round(lost / days, 2)
    return Forecast(
        SHRINKING, today + datetime.timedelta(days=days_left), daily_outflow
    )
