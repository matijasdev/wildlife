from types import SimpleNamespace

from app.services.stickers import (
    EXCLUDED_STICKER_ACHIEVEMENTS,
    _achievement_sticker_ids,
)


def animals():
    biomes = ["Forest", "Ocean", "Desert", "Grassland", "Freshwater", "Mountains"]
    statuses = ["LC", "NT", "VU", "EN", "CR"]

    return [
        SimpleNamespace(
            id=index,
            biome=biomes[index % len(biomes)],
            status=statuses[index % len(statuses)],
        )
        for index in range(1, 13)
    ]


def overview():
    def track(title):
        return {"title": title, "target": 10, "unit": "steps"}

    return {
        "categories": [
            {"name": "Streaks", "tracks": [track("Answer streak"), track("Perfect run")]},
            {"name": "Daily", "tracks": [track("Daily warmup"), track("Daily commitment")]},
            {"name": "Consistency", "tracks": [track("Regular days")]},
            {"name": "Discovery", "tracks": [track("First discoveries")]},
            {"name": "Volume", "tracks": [track("Questions regular")]},
            {"name": "Skill", "tracks": [track("Accuracy")]},
            {"name": "Progress", "tracks": [track("Level adept")]},
            {"name": "Biomes", "tracks": [track("Forest completion")]},
            {"name": "Routine", "tracks": [track("Weekend routine")]},
        ]
    }


def test_every_species_has_two_different_category_achievements():
    catalog = animals()
    mapping = _achievement_sticker_ids(catalog, overview())

    by_species = {animal.id: [] for animal in catalog}

    for (category, title), species_ids in mapping.items():
        for species_id in species_ids:
            by_species[species_id].append((category, title))

    assert all(len(options) == 2 for options in by_species.values())
    assert all(
        len({category for category, _ in options}) == 2
        for options in by_species.values()
    )


def test_excluded_and_meta_achievements_do_not_award_stickers():
    mapping = _achievement_sticker_ids(animals(), overview())

    assert "Daily commitment" not in {
        title for _, title in mapping
    }
    assert "Weekend routine" not in {
        title for _, title in mapping
    }
    assert "Forest completion" not in {
        title for _, title in mapping
    }
    assert EXCLUDED_STICKER_ACHIEVEMENTS.isdisjoint(
        {title for _, title in mapping}
    )
