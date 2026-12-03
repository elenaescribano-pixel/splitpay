"""Tests for the calculation of the days each member stayed per month."""

from datetime import date

import pytest

from splitpay.members.storage import days_stayed, parse_month


def test_whole_month():
    assert days_stayed(date(2026, 1, 1), None, 2026, 11) == 30


def test_lived_there_the_whole_month_and_left_later():
    assert days_stayed(date(2026, 1, 1), date(2027, 3, 1), 2026, 12) == 31


def test_moved_in_mid_month():
    # 20 to 30 November, both included
    assert days_stayed(date(2026, 11, 20), None, 2026, 11) == 11


def test_moved_out_mid_month():
    # 1 to 10 November, both included
    assert days_stayed(date(2026, 1, 1), date(2026, 11, 10), 2026, 11) == 10


def test_moved_in_and_out_in_the_same_month():
    assert days_stayed(date(2026, 11, 5), date(2026, 11, 14), 2026, 11) == 10


def test_moved_in_on_the_last_day():
    assert days_stayed(date(2026, 11, 30), None, 2026, 11) == 1


def test_moved_out_on_the_first_day():
    assert days_stayed(date(2026, 1, 1), date(2026, 11, 1), 2026, 11) == 1


def test_not_moved_in_yet():
    assert days_stayed(date(2026, 12, 1), None, 2026, 11) == 0


def test_already_left():
    assert days_stayed(date(2026, 1, 1), date(2026, 10, 31), 2026, 11) == 0


@pytest.mark.parametrize(("year", "days"), [(2026, 28), (2028, 29)])
def test_february_and_leap_years(year, days):
    assert days_stayed(date(2020, 1, 1), None, year, 2) == days


def test_parse_month():
    assert parse_month("2026-11") == (2026, 11)


@pytest.mark.parametrize("text", ["2026-13", "november", "2026/11", ""])
def test_parse_month_rejects_wrong_months(text):
    with pytest.raises(ValueError):
        parse_month(text)
