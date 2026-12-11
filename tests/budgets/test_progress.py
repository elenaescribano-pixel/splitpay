"""Tests for the calculated result of Budgets: percent spent, pace and forecast."""

import datetime
from decimal import Decimal

from splitpay.budgets.progress import budget_progress, days_passed

DECEMBER = "2026-12"  # 31 days


def test_days_passed_in_the_middle_of_the_month():
    assert days_passed(DECEMBER, datetime.date(2026, 12, 10)) == (10, 31)


def test_days_passed_before_and_after_the_month():
    assert days_passed(DECEMBER, datetime.date(2026, 11, 30)) == (0, 31)
    assert days_passed(DECEMBER, datetime.date(2027, 1, 5)) == (31, 31)


def test_days_in_february_of_a_leap_year():
    assert days_passed("2028-02", datetime.date(2028, 3, 1)) == (29, 29)


def test_on_track():
    # 310.00 for 31 days is 10.00 a day: by the 10th, 100.00 is expected.
    progress = budget_progress(
        Decimal("310.00"), Decimal("80.00"), DECEMBER, datetime.date(2026, 12, 10)
    )

    assert progress.percent_spent == Decimal("25.8")
    assert progress.expected_by_now == Decimal("100.00")
    assert progress.forecast == Decimal("248.00")  # 8.00 a day, for 31 days
    assert progress.pace == "on_track"


def test_spending_too_fast():
    progress = budget_progress(
        Decimal("310.00"), Decimal("150.00"), DECEMBER, datetime.date(2026, 12, 10)
    )

    assert progress.pace == "too_fast"
    assert progress.forecast == Decimal("465.00")  # 15.00 a day, over the budget


def test_over_the_budget():
    progress = budget_progress(
        Decimal("100.00"), Decimal("120.00"), DECEMBER, datetime.date(2026, 12, 31)
    )

    assert progress.percent_spent == Decimal("120.0")
    assert progress.pace == "over"


def test_before_the_month_starts():
    progress = budget_progress(
        Decimal("100.00"), Decimal("0.00"), DECEMBER, datetime.date(2026, 11, 20)
    )

    assert progress.expected_by_now == Decimal("0.00")
    assert progress.forecast == Decimal("0.00")
    assert progress.pace == "not_started"


def test_the_amounts_have_cents():
    # 100.00 / 31 * 10 = 32.258..., rounded to 32.26.
    progress = budget_progress(
        Decimal("100.00"), Decimal("10.00"), DECEMBER, datetime.date(2026, 12, 10)
    )

    assert progress.expected_by_now == Decimal("32.26")
    assert progress.forecast == Decimal("31.00")
