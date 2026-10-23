from app.services.scoring import (
    calculate_penalty,
    calculate_score,
    calculate_streak_points,
)


def test_score_grows_until_bonus_cap():
    assert calculate_score(1) == 10
    assert calculate_score(2) == 11
    assert calculate_score(11) == 20
    assert calculate_score(20) == 20


def test_penalty_is_capped():
    assert calculate_penalty(0) == 0
    assert calculate_penalty(1) == -1
    assert calculate_penalty(3) == -3
    assert calculate_penalty(9) == -3


def test_streak_points_add_each_round():
    assert calculate_streak_points(0) == 0
    assert calculate_streak_points(1) == 10
    assert calculate_streak_points(3) == 33
    assert calculate_streak_points(11) == 165
