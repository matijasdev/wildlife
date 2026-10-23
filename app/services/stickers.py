from app.queries.biomes import get_biomes
from app.queries.species import get_all_species
from app.queries.tasks import get_claimed_keys, record_claims
from app.services.achievements import get_achievements_overview


STICKER_PERIOD = "sticker"
STICKER_PREFIX = "sticker_"

# Achievement stickers are chosen from a biome that matches the track's
# theme. Biomes and IUCN tracks use the biome/status named in their title.
CATEGORY_BIOMES = {
    "Streaks": "Grassland",
    "Daily": "Coastal",
    "Consistency": "Forest",
    "Routine": "Desert",
    "Volume": "Ocean",
    "Skill": "Mountains",
    "Progress": "Freshwater",
}


EXCLUDED_STICKER_ACHIEVEMENTS = {
    "Unstoppable",
    "Century streak",
    "Legendary streak",
    "Daily streak",
    "Daily attendance",
    "Daily commitment",
    "Century days",
    "Dedicated days",
    "Correct daily run",
    "Species discovered",
    "Species pages visited",
    "Biomes completed",
    "All biomes visited",
    "Vulnerable expert",
    "Endangered expert",
    "Critically Endangered expert",
    "Questions answered",
    "Questions champion",
    "Answer legend",
    "Answer grandmaster",
    "Answer sage",
    "Games veteran",
    "Games legend",
    "Games marathon",
    "Games ultra",
    "Level expert",
    "Level legend",
    "Level veteran",
    "Level paragon",
    "Level mythic",
    "Level ascendant",
    "Level celestial",
    "Level apex",
    "Level immortal",
    "Level centurion",
    "XP master",
    "Badges earned",
}


def _achievement_sticker_ids(animals, overview):
    """Give each species two reasonable achievements from different areas.

    Biome/routine meta-tracks and ultra-long grind tracks are excluded from
    the sticker pool. The remaining tracks are spread evenly so no single
    achievement has to carry an excessive number of species.
    """

    tracks = []

    for category in overview["categories"]:

        category_name = category["name"]

        if category_name in ("Biomes", "Routine"):
            continue

        for track in category["tracks"]:

            if track["title"] in EXCLUDED_STICKER_ACHIEVEMENTS:
                continue

            tracks.append({
                "key": (category_name, track["title"]),
                "category": category_name,
                "index": len(tracks),
            })

    assigned = {
        track["key"]: []
        for track in tracks
    }

    loads = {
        track["key"]: 0
        for track in tracks
    }

    for animal in animals:

        first = min(
            tracks,
            key=lambda track: (
                loads[track["key"]],
                track["index"]
            )
        )

        second = min(
            (
                track for track in tracks
                if track["category"] != first["category"]
            ),
            key=lambda track: (
                loads[track["key"]],
                track["index"]
            )
        )

        for track in (first, second):
            assigned[track["key"]].append(animal.id)
            loads[track["key"]] += 1

    return {
        key: sorted(set(species_ids))
        for key, species_ids in assigned.items()
    }


def get_collected_species_ids(user_id):
    """Return stickers earned through achievements and completed biomes.

    Completing a biome awards every sticker in that biome. Completed
    achievements award their assigned stickers, with every species having
    more than one achievement that can unlock it.
    """

    if not user_id:
        return set()

    animals = sorted(
        get_all_species(),
        key=lambda animal: animal.id
    )

    if not animals:
        return set()

    by_biome = {}

    for animal in animals:
        by_biome.setdefault(animal.biome, set()).add(animal.id)

    eligible = set()

    for biome in get_biomes(user_id):
        if biome.total and biome.completed >= biome.total:
            eligible.update(by_biome.get(biome.biome, set()))

    overview = get_achievements_overview(user_id)

    achievement_stickers = _achievement_sticker_ids(
        animals,
        overview
    )

    for category in overview["categories"]:
        for track in category["tracks"]:

            if track["complete"]:
                eligible.update(
                    achievement_stickers.get(
                        (category["name"], track["title"]),
                        []
                    )
                )

    claimed = {
        int(key[len(STICKER_PREFIX):])
        for key in get_claimed_keys(user_id, STICKER_PERIOD)
        if (
            key.startswith(STICKER_PREFIX)
            and key[len(STICKER_PREFIX):].isdigit()
        )
    }

    missing = eligible - claimed

    if missing:
        record_claims(
            user_id,
            [
                f"{STICKER_PREFIX}{animal_id}"
                for animal_id in sorted(missing)
            ],
            STICKER_PERIOD
        )

    return claimed | missing


def get_sticker_sources(user_id, species_id):
    """Return the achievement and biome sources that award one sticker."""

    if not user_id:
        return []

    animals = sorted(
        get_all_species(),
        key=lambda animal: animal.id
    )

    animal = next(
        (item for item in animals if item.id == species_id),
        None
    )

    if not animal:
        return []

    overview = get_achievements_overview(user_id)

    assignment = _achievement_sticker_ids(animals, overview)

    sources = []

    for category in overview["categories"]:
        for track in category["tracks"]:

            if species_id not in assignment.get(
                (category["name"], track["title"]),
                []
            ):
                continue

            sources.append({
                "type": "achievement",
                "category": category["name"],
                "title": track["title"],
                "current": min(track["current"], track["target"]),
                "target": track["target"],
                "unit": track["unit"],
                "complete": track["complete"],
                "url": f"/achievements#{track['anchor']}"
            })

    biome = next(
        (
            item for item in get_biomes(user_id)
            if item.biome == animal.biome
        ),
        None
    )

    if biome:

        sources.append({
            "type": "biome",
            "title": f"Answer correctly in a round featuring every {animal.biome} species",
            "current": biome.completed,
            "target": biome.total,
            "unit": "species",
            "complete": bool(
                biome.total and biome.completed >= biome.total
            ),
            "url": f"/profile/journal?biome={animal.biome}#journal"
        })

    return sources
