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


def test_money_put_in_every_month_makes_the_pot_last_longer():
    # Spending: -100.00 and -50.00 in the last 30 days = 5.00 a day.
    # Top-ups: 100.00 on 15 October and 100.00 on 15 November. In the 90 days of
    # the top-up window (12 September to 10 December) that is 200.00 = 2.22 a day.
    # The pot loses 5.00 - 2.22 = 2.78 a day (7500 / 2700). The balance is
    # 500 + 200 - 150 = 550.00, which lasts 550 * 2700 // 7500 = 198 days.
    # 10 December + 198 days = 26 June.
    movements = [move("2026-09-01", "500.00"), move("2026-10-15", "100.00")]
    movements += [move("2026-11-15", "100.00"), move("2026-11-20", "-100.00")]
    movements.append(move("2026-12-05", "-50.00"))

    forecast = predict_run_out(total(movements), movements, TODAY)

    assert forecast.status == SHRINKING
    assert forecast.daily_outflow == Decimal("2.78")
    assert forecast.monthly_topups == Decimal("66.67")
    assert forecast.run_out_date == datetime.date(2027, 6, 26)


def test_without_the_top_ups_the_same_spending_runs_out_sooner():
    # The same spending as before (5.00 a day) but nobody puts money in: the
    # balance is 500 - 150 = 350.00, so it lasts 70 days (18 February).
    movements = [move("2026-09-01", "500.00"), move("2026-11-20", "-100.00")]
    movements.append(move("2026-12-05", "-50.00"))

    forecast = predict_run_out(total(movements), movements, TODAY)

    assert forecast.status == SHRINKING
    assert forecast.daily_outflow == Decimal("5.00")
    assert forecast.monthly_topups == Decimal("0.00")
    assert forecast.run_out_date == datetime.date(2027, 2, 18)


def test_top_ups_that_are_bigger_than_the_spending_stop_the_prediction():
    # Spending: -90.00 in 30 days = 3.00 a day. Top-ups: 150.00 on 15 October and
    # 150.00 on 5 November = 300.00 in 90 days = 3.33 a day. The 30 days alone have
    # no top-up and would say "shrinking", but with the 90 days the pot grows.
    movements = [move("2026-09-01", "100.00"), move("2026-10-15", "150.00")]
    movements += [move("2026-11-05", "150.00"), move("2026-11-20", "-90.00")]

    forecast = predict_run_out(total(movements), movements, TODAY)

    assert forecast.status == NOT_SHRINKING
    assert forecast.run_out_date is None
    assert forecast.daily_outflow is None
    assert forecast.monthly_topups == Decimal("100.00")


def test_a_top_up_older_than_90_days_does_not_count():
    # The top-up of 20 August is before the top-up window (it starts on 12
    # September). Spending: -90.00 in 30 days = 3.00 a day. The balance is
    # 500 + 100 - 90 = 510.00, which lasts 170 days (29 May).
    movements = [move("2026-08-01", "500.00"), move("2026-08-20", "100.00")]
    movements.append(move("2026-11-20", "-90.00"))

    forecast = predict_run_out(total(movements), movements, TODAY)

    assert forecast.status == SHRINKING
    assert forecast.monthly_topups == Decimal("0.00")
    assert forecast.daily_outflow == Decimal("3.00")
    assert forecast.run_out_date == datetime.date(2027, 5, 29)


def test_a_top_up_in_a_new_pot_counts_but_its_first_day_does_not():
    # The pot started on 30 November with 100.00 (starting money, not a top-up).
    # In the 10 days after it: +30.00 and -50.00. Top-ups: 30.00 in 10 days is
    # 90.00 a month. The pot loses 5.00 - 3.00 = 2.00 a day. The balance is 80.00,
    # which lasts 40 days (19 January).
    movements = [move("2026-11-30", "100.00"), move("2026-12-02", "30.00")]
    movements.append(move("2026-12-06", "-50.00"))

    forecast = predict_run_out(Decimal("80.00"), movements, TODAY)

    assert forecast.status == SHRINKING
    assert forecast.monthly_topups == Decimal("90.00")
    assert forecast.daily_outflow == Decimal("2.00")
    assert forecast.run_out_date == datetime.date(2027, 1, 19)


def test_a_top_up_after_today_does_not_count():
    # The 500.00 of 20 December hasn't happened yet: the same as the new pot above.
    movements = [move("2026-11-30", "100.00"), move("2026-12-06", "-50.00")]
    movements.append(move("2026-12-20", "500.00"))

    forecast = predict_run_out(Decimal("50.00"), movements, TODAY)

    assert forecast.status == SHRINKING
    assert forecast.monthly_topups == Decimal("0.00")
    assert forecast.run_out_date == datetime.date(2026, 12, 20)


def test_there_are_no_top_ups_to_show_without_enough_data():
    movements = [move("2026-12-04", "100.00"), move("2026-12-06", "20.00")]

    forecast = predict_run_out(Decimal("120.00"), movements, TODAY)

    assert forecast.status == NOT_ENOUGH_DATA
    assert forecast.monthly_topups is None


def test_alert_when_the_pot_is_about_to_run_out():
    # Started on 30 November with 100.00, then -90.00 on 6 December: 9.00 a day.
    # The balance is 10.00, which lasts 1 day.
    movements = [move("2026-11-30", "100.00"), move("2026-12-06", "-90.00")]

    forecast = predict_run_out(Decimal("10.00"), movements, TODAY)

    assert forecast.status == SHRINKING
    assert forecast.days_left == 1
    assert forecast.run_out_date == datetime.date(2026, 12, 11)
    assert forecast.runs_out_soon is True


def test_alert_with_exactly_7_days_left():
    # -50.00 in 10 days = 5.00 a day. The balance is 85 - 50 = 35.00 = 7 days.
    movements = [move("2026-11-30", "85.00"), move("2026-12-06", "-50.00")]

    forecast = predict_run_out(Decimal("35.00"), movements, TODAY)

    assert forecast.days_left == 7
    assert forecast.runs_out_soon is True


def test_no_alert_with_8_days_left():
    # The same spending, but the balance is 90 - 50 = 40.00 = 8 days.
    movements = [move("2026-11-30", "90.00"), move("2026-12-06", "-50.00")]

    forecast = predict_run_out(Decimal("40.00"), movements, TODAY)

    assert forecast.days_left == 8
    assert forecast.runs_out_soon is False


def test_top_ups_can_stop_the_alert():
    # Without top-ups: balance 70 - 50 = 20.00 at 5.00 a day is 4 days: alert.
    without = [move("2026-11-30", "70.00"), move("2026-12-06", "-50.00")]
    # With a top-up of 40.00 the pot loses 1.00 a day, and the balance is 60.00:
    # 60 days, so there is no alert.
    with_topup = [*without, move("2026-12-02", "40.00")]

    forecast_without = predict_run_out(total(without), without, TODAY)
    forecast_with = predict_run_out(total(with_topup), with_topup, TODAY)

    assert forecast_without.runs_out_soon is True
    assert forecast_with.days_left == 60
    assert forecast_with.runs_out_soon is False


def test_no_alert_if_the_pot_does_not_shrink():
    # Even with a balance of 0.00, a pot that is not losing money doesn't run out.
    movements = [move("2026-10-01", "50.00"), move("2026-11-12", "100.00")]
    movements.append(move("2026-12-01", "-40.00"))

    forecast = predict_run_out(Decimal("0.00"), movements, TODAY)

    assert forecast.status == NOT_SHRINKING
    assert forecast.days_left is None
    assert forecast.runs_out_soon is False


def test_no_alert_without_enough_data():
    movements = [move("2026-12-04", "100.00"), move("2026-12-06", "-35.00")]

    forecast = predict_run_out(Decimal("65.00"), movements, TODAY)

    assert forecast.status == NOT_ENOUGH_DATA
    assert forecast.runs_out_soon is False
