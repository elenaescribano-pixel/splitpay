"""Tests for predict_run_out: when will the pot run out?

They don't need the database: a PotMovement that is never saved is enough.
Every test pretends that today is 10 December 2026. The window of 30 days is then
from 11 November to 10 December.
"""

import datetime
from decimal import Decimal

from splitpay.pot.forecast import (
    NOT_ENOUGH_DATA,
    NOT_SHRINKING,
    SHRINKING,
    predict_run_out,
)
from splitpay.pot.models import PotMovement

TODAY = datetime.date(2026, 12, 10)


def move(day, amount):
    """A pot movement on that day (not saved in any database)."""
    return PotMovement(
        date=datetime.date.fromisoformat(day),
        description="test",
        amount=Decimal(amount),
        member_id=1,
    )


def total(movements):
    return sum((m.amount for m in movements), Decimal("0.00"))


def test_the_pot_loses_money_every_day():
    # The 300.00 of 1 November is before the window, so it doesn't count.
    # In the window: -60.00 and -30.00 = -90.00 in 30 days = 3.00 a day.
    # The balance is 300 - 60 - 30 = 210.00, and 210 / 3 = 70 days.
    # 10 December + 70 days = 18 February.
    movements = [move("2026-11-01", "300.00"), move("2026-11-20", "-60.00")]
    movements.append(move("2026-12-05", "-30.00"))

    forecast = predict_run_out(total(movements), movements, TODAY)

    assert forecast.status == SHRINKING
    assert forecast.daily_outflow == Decimal("3.00")
    assert forecast.run_out_date == datetime.date(2027, 2, 18)


def test_a_pot_that_grows_never_runs_out():
    # In the window: +100.00 and -40.00 = +60.00.
    movements = [move("2026-10-01", "50.00"), move("2026-11-12", "100.00")]
    movements.append(move("2026-12-01", "-40.00"))

    forecast = predict_run_out(Decimal("110.00"), movements, TODAY)

    assert forecast.status == NOT_SHRINKING
    assert forecast.run_out_date is None
    assert forecast.daily_outflow is None


def test_less_than_seven_days_of_history_is_not_enough_data():
    # Started on 4 December: only 6 days after it (5 to 10 December).
    movements = [move("2026-12-04", "100.00"), move("2026-12-06", "-35.00")]

    forecast = predict_run_out(Decimal("65.00"), movements, TODAY)

    assert forecast.status == NOT_ENOUGH_DATA
    assert forecast.run_out_date is None


def test_a_new_pot_does_not_count_its_first_day():
    # The pot started on 30 November with 100.00: that is its starting money.
    # We look at the 10 days after it (1 to 10 December): -50.00 in 10 days = 5.00
    # a day. The balance is 100 - 50 = 50.00 and 50 / 5 = 10 days.
    movements = [move("2026-11-30", "100.00"), move("2026-12-06", "-50.00")]

    forecast = predict_run_out(Decimal("50.00"), movements, TODAY)

    assert forecast.status == SHRINKING
    assert forecast.daily_outflow == Decimal("5.00")
    assert forecast.run_out_date == datetime.date(2026, 12, 20)
