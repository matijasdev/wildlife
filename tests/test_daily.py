from datetime import date
from types import SimpleNamespace

from app.services.daily import (
    daily_number,
    get_best_daily_streak,
    get_complete_daily_weekend_count,
    get_complete_daily_workweek_count,
    get_daily_streak,
)


def rows(numbers):
    return [
        SimpleNamespace(daily_number=number)
        for number in numbers
    ]


def test_daily_number_is_today_ordinal():
    assert daily_number() == date.today().toordinal()


def test_daily_streak_counts_back_from_today():
    today = date.today().toordinal()

    assert get_daily_streak(rows([today, today - 1, today - 2])) == 3
    assert get_daily_streak(rows([today, today - 2])) == 1
    assert get_daily_streak([]) == 0


def test_best_daily_streak_handles_gaps():
    numbers = [1, 2, 3, 7, 8]

    assert get_best_daily_streak(rows(numbers)) == 3


def test_complete_workweek_count():
    monday = date(2026, 10, 19).toordinal()
    numbers = [monday + offset for offset in range(5)]

    assert get_complete_daily_workweek_count(rows(numbers)) == 1


def test_complete_weekend_count():
    saturday = date(2026, 10, 24).toordinal()
    numbers = [saturday, saturday + 1]

    assert get_complete_daily_weekend_count(rows(numbers)) == 1
