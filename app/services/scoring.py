BASE_POINTS = 10
MAX_STREAK_BONUS = 10
MAX_LOSING_STREAK = 3


def calculate_score(streak):

    return BASE_POINTS + min(streak - 1, MAX_STREAK_BONUS)


def calculate_penalty(losing_streak):

    if losing_streak <= 0:
        return 0

    return -min(losing_streak, MAX_LOSING_STREAK)


def calculate_streak_points(streak):

    if streak <= 0:
        return 0

    return sum(
        calculate_score(current)
        for current in range(1, streak + 1)
    )
