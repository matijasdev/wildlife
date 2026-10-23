from types import SimpleNamespace

import pytest

from app.services.conservation import get_status_info
from app.services.game_logic import get_more_endangered


def animal(status):
    return SimpleNamespace(status=status)


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("LC", "NT", "NT"),
        ("NT", "VU", "VU"),
        ("VU", "EN", "EN"),
        ("EN", "CR", "CR"),
        ("CR", "LC", "CR"),
    ],
)
def test_more_endangered_species_wins(first, second, expected):
    winner = get_more_endangered(animal(first), animal(second))

    assert winner.status == expected


def test_equal_status_keeps_first_species():
    winner = get_more_endangered(animal("EN"), animal("EN"))

    assert winner.status == "EN"


def test_status_info_contains_all_game_statuses():
    for status in ("LC", "NT", "VU", "EN", "CR"):
        info = get_status_info(status)

        assert info["name"]
        assert info["description"]
