from app.services.levels import LEVEL_THRESHOLDS, get_level_info


def test_level_boundaries():
    assert get_level_info(0)["level"] == 1
    assert get_level_info(69)["level"] == 1
    assert get_level_info(70)["level"] == 2
    assert get_level_info(170)["level"] == 3


def test_level_progress_values():
    info = get_level_info(120)

    assert info["level"] == 2
    assert info["into_level"] == 50
    assert info["level_span"] == 100
    assert info["next_level_score"] == 170
    assert info["percent"] == 50


def test_max_level_has_no_next_level():
    info = get_level_info(LEVEL_THRESHOLDS[-1])

    assert info["level"] == 100
    assert info["next_level_score"] is None
    assert info["level_span"] == 0
    assert info["percent"] == 100
