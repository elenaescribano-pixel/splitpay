"""How a budget is going: the calculated result of the Budgets module.

Only maths, no database (like splits.py in Expenses and forecast.py in Pot).

For a budget of a month, and what was spent so far in its category:
- percent spent: spent / amount, as a percentage;
- expected by now: what the budget allows for the days of the month that have
  passed, if the money were spent evenly every day;
- pace: "over" if more than the whole budget was spent, "too_fast" if more than
  expected by now, "on_track" if not, and "not_started" before the month;
- forecast: what will be spent by the end of the month if the spending goes on
  at the same daily rate.
"""

import calendar
import datetime
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
TENTH = Decimal("0.1")


@dataclass
class Progress:
    """How one budget is going on a given day."""

    spent: Decimal
    percent_spent: Decimal
    expected_by_now: Decimal
    forecast: Decimal
    pace: str  # "not_started", "on_track", "too_fast" or "over"


def days_passed(month: str, today: datetime.date) -> tuple[int, int]:
    """The days of the month that have passed by today, and the days in the month.

    Today counts as passed. Before the month it is 0; after it, all its days.
    """
    year, number = (int(part) for part in month.split("-"))
    days_in_month = calendar.monthrange(year, number)[1]
    first_day = datetime.date(year, number, 1)
    last_day = datetime.date(year, number, days_in_month)
    if today < first_day:
        return 0, days_in_month
    if today > last_day:
        return days_in_month, days_in_month
    return today.day, days_in_month


def budget_progress(
    amount: Decimal, spent: Decimal, month: str, today: datetime.date
) -> Progress:
    """How a budget of `amount` for `month` is going, with `spent` so far."""
    passed, days_in_month = days_passed(month, today)

    percent = (spent / amount * 100).quantize(TENTH, rounding=ROUND_HALF_UP)
    expected = (amount * passed / days_in_month).quantize(CENT, ROUND_HALF_UP)
    if passed == 0:
        forecast = spent  # nothing to project yet
    else:
        forecast = (spent / passed * days_in_month).quantize(CENT, ROUND_HALF_UP)

    if passed == 0:
        pace = "not_started"
    elif spent > amount:
        pace = "over"
    elif spent > expected:
        pace = "too_fast"
    else:
        pace = "on_track"

    return Progress(spent, percent, expected, forecast, pace)
