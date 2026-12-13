"""When will the pot run out? Only maths, no database (like splits.py in Expenses).

The method, in plain words:
1. Spending: look at the last 30 days (today included). If the pot is newer than
   that, look only at the days after its first day: the money of the first day is
   the money the pot started with, not money that came in. Add up the money taken
   out in those days.
2. Top-ups: money is usually put in once a month, so 30 days can have a deposit or
   not by chance. To see the monthly rhythm we look at the last 90 days (same rule
   for a new pot) and add up the money put in.
3. Each of them is divided by its days, to have an average per day. The pot loses
   (spending per day - top-ups per day) every day, on average.
4. If that is 0 or less, the pot is not shrinking, so it doesn't run out. If not,
   the balance lasts balance / that average days, rounded down.
5. Alert: if the pot lasts 7 days or less, it is about to run out.
"""

import datetime
from dataclasses import dataclass
from decimal import Decimal

from splitpay.pot.models import PotMovement

WINDOW_DAYS = 30  # how many days back we look at the spending
TOPUP_WINDOW_DAYS = 90  # how many days back we look at the money put in
MIN_DAYS = 7  # with less history than this, we don't guess
ALERT_DAYS = 7  # if the pot lasts this many days or less, we warn
# a month counts as 30 days, so the average doesn't depend on which month it is
DAYS_PER_MONTH = 30

SHRINKING = "shrinking"
NOT_SHRINKING = "not_shrinking"
NOT_ENOUGH_DATA = "not_enough_data"


@dataclass
class Forecast:
    """The prediction. If the pot doesn't run out, the run-out values are None."""

    status: str  # SHRINKING, NOT_SHRINKING or NOT_ENOUGH_DATA
    run_out_date: datetime.date | None = None
    daily_outflow: Decimal | None = None  # what the pot loses each day, on average
    monthly_topups: Decimal | None = None  # what is put in each month, on average
    days_left: int | None = None  # the days from today until the pot runs out
    runs_out_soon: bool = False  # True if days_left is ALERT_DAYS or less


def window_start(
    first_day: datetime.date, today: datetime.date, window_days: int
) -> datetime.date:
    """The first day we look at: `window_days` days back, today included.

    If the pot is newer than that, its first day is the starting money, so we
    count from the next day (otherwise the first deposit would always make the pot
    look like it is growing).
    """
    start = today - datetime.timedelta(days=window_days - 1)
    if first_day >= start:
        start = first_day + datetime.timedelta(days=1)
    return start


def predict_run_out(
    balance: Decimal, movements: list[PotMovement], today: datetime.date
) -> Forecast:
    """Predicts the day the pot runs out, from its movements until today."""
    # Movements after today haven't happened yet, so they don't count.
    past = [m for m in movements if m.date <= today]
    if not past:
        return Forecast(NOT_ENOUGH_DATA)

    first_day = min(m.date for m in past)
    start = window_start(first_day, today, WINDOW_DAYS)
    days = (today - start).days + 1
    if days < MIN_DAYS:
        return Forecast(NOT_ENOUGH_DATA)

    # The money taken out in the spending window (a positive number).
    spent = -sum(
        (m.amount for m in past if m.date >= start and m.amount < 0), Decimal("0.00")
    )

    # The money put in, in the (longer) top-up window.
    topup_start = window_start(first_day, today, TOPUP_WINDOW_DAYS)
    topup_days = (today - topup_start).days + 1
    topups = sum(
        (m.amount for m in past if m.date >= topup_start and m.amount > 0),
        Decimal("0.00"),
    )
    monthly_topups = round(topups / topup_days * DAYS_PER_MONTH, 2)

    # The pot loses spent / days - topups / topup_days a day. To not round the
    # averages, we multiply everything by days * topup_days. Then the loss per day
    # is lost / (days * topup_days).
    lost = spent * topup_days - topups * days
    if lost <= 0:
        return Forecast(NOT_SHRINKING, monthly_topups=monthly_topups)

    # // is the division that rounds down.
    days_left = int(balance * days * topup_days // lost)
    daily_outflow = round(lost / (days * topup_days), 2)
    return Forecast(
        SHRINKING,
        today + datetime.timedelta(days=days_left),
        daily_outflow,
        monthly_topups,
        days_left,
        days_left <= ALERT_DAYS,
    )
