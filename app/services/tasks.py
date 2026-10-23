from datetime import date, datetime, time, timedelta

from app.queries.game_history import get_game_activity
from app.queries.daily_history import get_daily_history_range
from app.queries.tasks import get_claimed_keys, record_claim
from app.queries.progress import get_progress, update_progress

from app.services.daily import daily_number


# Daily and weekly tasks are derived entirely from existing game history,
# so no per-task progress needs to be stored. Only the claim is recorded.
# ``metric`` selects which value is compared against ``target``.
DAILY_TASKS = [
    {"key": "daily_play_5", "label": "Play 5 rounds", "metric": "games",
     "target": 5, "reward": 15},
    {"key": "daily_correct_4", "label": "Answer 4 correctly", "metric": "correct",
     "target": 4, "reward": 20},
    {"key": "daily_streak_3", "label": "Get 3 correct in a row", "metric": "run",
     "target": 3, "reward": 25},
    {"key": "daily_challenge", "label": "Solve the daily challenge", "metric": "daily",
     "target": 1, "reward": 30},
]

WEEKLY_TASKS = [
    {"key": "weekly_play_25", "label": "Play 25 rounds", "metric": "games",
     "target": 25, "reward": 60},
    {"key": "weekly_correct_20", "label": "Answer 20 correctly", "metric": "correct",
     "target": 20, "reward": 80},
    {"key": "weekly_streak_7", "label": "Reach a 7-answer streak", "metric": "run",
     "target": 7, "reward": 90},
    {"key": "weekly_dailies_5", "label": "Solve 5 daily challenges", "metric": "daily",
     "target": 5, "reward": 100},
]


def _best_run(row_correct):
    """Longest run of consecutive correct answers."""

    best = 0
    run = 0

    for row in row_correct:

        if row.correct:
            run += 1
            best = max(best, run)
        else:
            run = 0

    return best


def _summary(user_id, start_day, end_day, start_number, end_number):

    start = datetime.combine(start_day, time.min)
    end = datetime.combine(end_day + timedelta(days=1), time.min)

    rows = get_game_activity(user_id, start, end)

    dailies = get_daily_history_range(user_id, start_number, end_number)
    daily_solved = sum(1 for row in dailies if row.correct)

    return {
        "games": len(rows),
        "correct": sum(1 for row in rows if row.correct),
        "run": _best_run(rows),
        "daily": daily_solved,
    }


def _decorate(tasks, summary, claimed):

    result = []

    for task in tasks:

        value = summary[task["metric"]]
        value = min(value, task["target"])

        result.append({
            **task,
            "value": value,
            "percent": round(100 * value / task["target"]),
            "complete": value >= task["target"],
            "claimed": task["key"] in claimed,
        })

    return result


def _period_bounds():
    """Return daily and weekly period labels plus their date ranges."""

    today = date.today()
    week_start = today - timedelta(days=today.weekday())

    return {
        "daily_period": today.isoformat(),
        "daily_start": today,
        "daily_end": today,
        "daily_number": daily_number(),
        "weekly_period": today.strftime("%G-W%V"),
        "weekly_start": week_start,
        "weekly_end": today,
        "weekly_start_number": week_start.toordinal(),
        "weekly_end_number": today.toordinal(),
    }


def get_task_board(user_id):

    bounds = _period_bounds()

    daily_summary = _summary(
        user_id,
        bounds["daily_start"],
        bounds["daily_end"],
        bounds["daily_number"],
        bounds["daily_number"],
    )

    weekly_summary = _summary(
        user_id,
        bounds["weekly_start"],
        bounds["weekly_end"],
        bounds["weekly_start_number"],
        bounds["weekly_end_number"],
    )

    daily_claimed = get_claimed_keys(user_id, bounds["daily_period"])
    weekly_claimed = get_claimed_keys(user_id, bounds["weekly_period"])

    daily = _decorate(DAILY_TASKS, daily_summary, daily_claimed)
    weekly = _decorate(WEEKLY_TASKS, weekly_summary, weekly_claimed)

    return {
        "daily": daily,
        "weekly": weekly,
        "daily_period": bounds["daily_period"],
        "weekly_period": bounds["weekly_period"],
        "daily_done": sum(1 for t in daily if t["complete"]),
        "daily_total": len(daily),
        "weekly_done": sum(1 for t in weekly if t["complete"]),
        "weekly_total": len(weekly),
    }


def get_task(user_id, task_key):

    board = get_task_board(user_id)

    for task in board["daily"] + board["weekly"]:
        if task["key"] == task_key:
            return task, board

    return None, board


def current_period(task_key):

    bounds = _period_bounds()

    if task_key.startswith("daily_"):
        return bounds["daily_period"]

    return bounds["weekly_period"]


# Bonus XP granted once when a daily attendance streak reaches each mark.
DAILY_STREAK_REWARDS = {
    3: 20,
    7: 50,
    14: 100,
    30: 200,
    60: 400,
    100: 750,
}


def claim_streak_reward(user_id, streak):
    """Grant the bonus XP for an exact daily-streak milestone, once."""

    reward = DAILY_STREAK_REWARDS.get(streak)

    if not reward:
        return None

    if not record_claim(user_id, "daily_streak", str(streak)):
        return None

    progress = get_progress(user_id)

    update_progress(
        user_id,
        max(progress.score, 0) + reward,
        progress.current_streak
    )

    return {"days": streak, "xp": reward}


def _pay_task(user_id, task, period):
    """Pay one completed task once. Returns True if it was newly paid."""

    if not record_claim(user_id, task["key"], period):
        return False

    progress = get_progress(user_id)

    update_progress(
        user_id,
        max(progress.score, 0) + task["reward"],
        progress.current_streak
    )

    return True


def _summarise_period(user_id, start_day, end_day):
    return _summary(
        user_id,
        start_day,
        end_day,
        start_day.toordinal(),
        end_day.toordinal(),
    )


def settle_expired_tasks(user_id, today=None):
    """Pay tasks from the period that just ended without a manual claim.

    There is no background worker, so expired periods are settled the next
    time the player is active. The claim ledger keeps this idempotent.
    """

    today = today or date.today()

    paid = []

    yesterday = today - timedelta(days=1)

    daily_period = yesterday.isoformat()

    daily_summary = _summarise_period(user_id, yesterday, yesterday)

    daily_claimed = get_claimed_keys(user_id, daily_period)

    for task in _decorate(DAILY_TASKS, daily_summary, daily_claimed):

        if task["complete"] and _pay_task(user_id, task, daily_period):

            paid.append(task)

    week_start = today - timedelta(days=today.weekday())

    previous_week_start = week_start - timedelta(days=7)
    previous_week_end = week_start - timedelta(days=1)

    weekly_period = previous_week_start.strftime("%G-W%V")

    weekly_summary = _summarise_period(
        user_id,
        previous_week_start,
        previous_week_end,
    )

    weekly_claimed = get_claimed_keys(user_id, weekly_period)

    for task in _decorate(WEEKLY_TASKS, weekly_summary, weekly_claimed):

        if task["complete"] and _pay_task(user_id, task, weekly_period):

            paid.append(task)

    return paid


def auto_claim_current_tasks(user_id, now=None):
    """Auto-claim completed tasks in the final hour of their period."""

    now = now or datetime.now()

    if now.hour < 23:

        return []

    board = get_task_board(user_id)

    tasks_to_check = list(board["daily"])

    if now.weekday() == 6:

        tasks_to_check += board["weekly"]

    paid = []

    for task in tasks_to_check:

        if not task["complete"] or task["claimed"]:

            continue

        period = current_period(task["key"])

        if _pay_task(user_id, task, period):

            paid.append(task)

    return paid

