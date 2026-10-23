import calendar
from datetime import date, datetime, timedelta
import random

from app.queries.daily_history import (
    get_daily_history_range,
    get_earliest_daily_number
)
from app.queries.species import get_all_species


# How many months back the daily calendar can be browsed.
MAX_CALENDAR_MONTHS = 24


def _months_back(first_of_month, count):
    """Return the first day of the month ``count`` months earlier."""

    index = first_of_month.year * 12 + (first_of_month.month - 1) - count

    return date(index // 12, index % 12 + 1, 1)


def daily_number():
    return date.today().toordinal()


def time_until_next_daily():

    tomorrow = datetime.combine(
        date.today() + timedelta(days=1),
        datetime.min.time()
    )

    total_minutes = int(
        (tomorrow - datetime.now()).total_seconds() // 60
    )

    hours, minutes = divmod(total_minutes, 60)

    if hours:
        return f"{hours}h {minutes}m"

    return f"{minutes}m"


def get_daily_species_pair():

    animals = get_all_species()

    if len(animals) < 2:
        raise Exception("Not enough species in database")

    generator = random.Random(daily_number())

    while True:

        first, second = generator.sample(animals, 2)

        if first.status != second.status:
            return first, second


def get_daily_streak(daily_numbers):

    if not daily_numbers:
        return 0

    streak = 0
    today = daily_number()

    for row in daily_numbers:

        if row.daily_number == today - streak:
            streak += 1
        else:
            break

    return streak


def get_best_daily_streak(daily_numbers):

    numbers = sorted({
        row.daily_number
        for row in daily_numbers
    })

    best = 0
    current = 0
    previous = None

    for number in numbers:

        if previous is not None and number == previous + 1:
            current += 1
        else:
            current = 1

        best = max(best, current)
        previous = number

    return best


def get_best_correct_daily_streak(daily_results):

    results = {
        row.daily_number: row.correct
        for row in daily_results
    }

    best = 0
    current = 0
    previous = None

    for number in sorted(results):

        if results[number] and (
            previous is None
            or number == previous + 1
        ):
            current += 1
        elif results[number]:
            current = 1
        else:
            current = 0

        best = max(best, current)
        previous = number

    return best


def get_complete_daily_workweek_count(daily_numbers):

    numbers = {
        row.daily_number
        for row in daily_numbers
    }

    return sum(
        1
        for number in numbers
        if (
            date.fromordinal(number).weekday() == 0
            and all(
                number + offset in numbers
                for offset in range(5)
            )
        )
    )


def get_complete_daily_weekend_count(daily_numbers):

    numbers = {
        row.daily_number
        for row in daily_numbers
    }

    return sum(
        1
        for number in numbers
        if (
            date.fromordinal(number).weekday() == 5
            and number + 1 in numbers
        )
    )


def has_complete_daily_workweek(daily_numbers):

    return get_complete_daily_workweek_count(daily_numbers) > 0


def has_complete_daily_weekend(daily_numbers):

    return get_complete_daily_weekend_count(daily_numbers) > 0


def build_daily_calendar(user_id, year=None, month=None, today=None):
    """Build one month's daily challenge history.

    Defaults to the current month. ``year``/``month`` (1-12) select the
    month to display so earlier months can be browsed.
    """

    today = today or date.today()

    current_first = today.replace(day=1)

    if year is None or month is None:
        year, month = today.year, today.month

    first_day = date(year, month, 1)

    if first_day > current_first:
        first_day = current_first
        year, month = current_first.year, current_first.month

    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)

    last_day = next_month - timedelta(days=1)

    rows = get_daily_history_range(
        user_id,
        first_day.toordinal(),
        last_day.toordinal()
    )

    results = {
        row.daily_number: row.correct
        for row in rows
    }

    weeks = []

    for week in calendar.Calendar(firstweekday=0).monthdayscalendar(
        year,
        month
    ):

        days = []

        for day in week:

            if not day:
                days.append(None)
                continue

            day_date = date(year, month, day)
            number = day_date.toordinal()

            if day_date > today:
                status = "future"
            elif number in results:
                status = "correct" if results[number] else "missed"
            else:
                status = "empty"

            days.append({
                "day": day,
                "status": status
            })

        weeks.append(days)

    while len(weeks) < 6:
        weeks.append([None] * 7)

    correct = sum(
        1 for week in weeks for entry in week
        if entry and entry["status"] == "correct"
    )

    missed = sum(
        1 for week in weeks for entry in week
        if entry and entry["status"] == "missed"
    )

    not_visited = sum(
        1 for week in weeks for entry in week
        if entry and entry["status"] == "empty"
    )

    future = sum(
        1 for week in weeks for entry in week
        if entry and entry["status"] == "future"
    )

    previous_month = first_day - timedelta(days=1)

    earliest = get_earliest_daily_number(user_id)

    if earliest:
        earliest_first = date.fromordinal(earliest).replace(day=1)
    else:
        earliest_first = current_first

    previous_month = previous_month.replace(day=1)

    # Always allow browsing back a fixed window, even before any daily was
    # played, so the earlier months are reachable.
    lookback_first = _months_back(current_first, MAX_CALENDAR_MONTHS)

    can_prev = previous_month >= min(earliest_first, lookback_first)
    can_next = first_day < current_first

    return {
        "month": first_day.strftime("%B"),
        "month_number": month,
        "year": year,
        "weekdays": list(calendar.day_abbr),
        "weeks": weeks,
        "correct": correct,
        "missed": missed,
        "incorrect": missed,
        "not_visited": not_visited,
        "future": future,
        "attempted": correct + missed,
        "is_current_month": first_day == current_first,
        "prev": (
            f"{previous_month.year}-{previous_month.month:02d}"
            if can_prev else None
        ),
        "next": (
            f"{next_month.year}-{next_month.month:02d}"
            if can_next else None
        )
    }