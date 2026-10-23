from app.queries.users import get_user_by_id
from app.queries.badges import get_user_badges
from app.queries.progress import get_progress
from app.services.badges import BADGE_CATALOG
from app.services.levels import get_level_info


# Cosmetic rewards are unlocked by reaching a level or earning a badge.
# The user's active choice is stored on the ``users`` row (``avatar`` and
# ``border``), while the list of what is unlocked is derived from stats,
# so no extra table is needed.
AVATARS = [
    {"key": "panda", "name": "Giant Panda",
     "image": "ailuropoda_melanoleuca.jpg",
     "unlock": {"type": "default"}},
    {"key": "amur_leopard", "name": "Amur Leopard",
     "image": "amur_leopard.jpg",
     "unlock": {"type": "badge", "name": "First Steps"}},
    {"key": "snow_leopard", "name": "Snow Leopard",
     "image": "panthera_uncia.jpg",
     "unlock": {"type": "level", "value": 2}},
    {"key": "red_panda", "name": "Red Panda",
     "image": "red_panda.jpg",
     "unlock": {"type": "badge", "name": "Getting Started"}},
    {"key": "green_turtle", "name": "Green Sea Turtle",
     "image": "green_sea_turtle.jpg",
     "unlock": {"type": "badge", "name": "Species Seeker"}},
    {"key": "penguin", "name": "African Penguin",
     "image": "spheniscus_demersus.jpg",
     "unlock": {"type": "badge", "name": "Daily Spark"}},
    {"key": "bear", "name": "Spectacled Bear",
     "image": "tremarctos_ornatus.jpg",
     "unlock": {"type": "badge", "name": "Century Club"}},
    {"key": "whale_shark", "name": "Whale Shark",
     "image": "whale_shark.jpg",
     "unlock": {"type": "level", "value": 5}},
    {"key": "gorilla", "name": "Mountain Gorilla",
     "image": "gorilla_gorilla.jpg",
     "unlock": {"type": "badge", "name": "Wildlife Expert"}},
    {"key": "tiger", "name": "Sumatran Tiger",
     "image": "sumatran_tiger.jpg",
     "unlock": {"type": "badge", "name": "Perfectionist"}},
    {"key": "otter", "name": "Sea Otter",
     "image": "enhydra_lutris.jpg",
     "unlock": {"type": "badge", "name": "Naturalist"}},
    {"key": "basking_shark", "name": "Basking Shark",
     "image": "cetorhinus_maximus.jpg",
     "unlock": {"type": "badge", "name": "Ascendant"}},
    {"key": "hornbill", "name": "Helmeted Hornbill",
     "image": "rhinoplax_vigil.jpg",
     "unlock": {"type": "badge", "name": "Completionist"}},
    {"key": "axolotl", "name": "Axolotl",
     "image": "axolotl.jpg",
     "unlock": {"type": "badge", "name": "Freshwater Guardian"}},
    {"key": "bison", "name": "American Bison",
     "image": "bison_bison.jpg",
     "unlock": {"type": "badge", "name": "Grassland Explorer"}},
    {"key": "giraffe", "name": "Giraffe",
     "image": "giraffa_camelopardalis.jpg",
     "unlock": {"type": "badge", "name": "Marathon"}},
    {"key": "chinchilla", "name": "Long-tailed Chinchilla",
     "image": "chinchilla_laniger.jpg",
     "unlock": {"type": "badge", "name": "Desert Dweller"}},
    {"key": "oryx", "name": "Arabian Oryx",
     "image": "arabian_oryx.jpg",
     "unlock": {"type": "badge", "name": "Biome Explorer"}},
    {"key": "gobi_bear", "name": "Gobi Bear",
     "image": "gobi_bear.jpg",
     "unlock": {"type": "badge", "name": "Comeback King"}},
    {"key": "elephant", "name": "Asian Elephant",
     "image": "elephas_maximus.jpg",
     "unlock": {"type": "badge", "name": "Field Guide"}},
    {"key": "sumatran_rhino", "name": "Sumatran Rhinoceros",
     "image": "dicerorhinus_sumatrensis.jpg",
     "unlock": {"type": "badge", "name": "Collector"}},
    {"key": "gharial", "name": "Gharial",
     "image": "gavialis_gangeticus.jpg",
     "unlock": {"type": "badge", "name": "Critically Endangered Champion"}},
    {"key": "okapi", "name": "Okapi",
     "image": "okapia_johnstoni.jpg",
     "unlock": {"type": "badge", "name": "Atlas"}},
    {"key": "koala", "name": "Koala",
     "image": "phascolarctos_cinereus.jpg",
     "unlock": {"type": "badge", "name": "Daily Regular"}},
]


BORDERS = [
    {"key": "none", "name": "Classic",
     "css": "border-classic", "unlock": {"type": "default"}},
    {"key": "leaf", "name": "Leaf",
     "css": "border-leaf", "unlock": {"type": "badge", "name": "Getting Started"}},
    {"key": "sky", "name": "Sky",
     "css": "border-sky", "unlock": {"type": "level", "value": 3}},
    {"key": "bronze", "name": "Bronze",
     "css": "border-bronze", "unlock": {"type": "level", "value": 5}},
    {"key": "silver", "name": "Silver",
     "css": "border-silver", "unlock": {"type": "level", "value": 8}},
    {"key": "gold", "name": "Gold",
     "css": "border-gold", "unlock": {"type": "level", "value": 11}},
    {"key": "emerald", "name": "Emerald",
     "css": "border-emerald", "unlock": {"type": "badge", "name": "Wildlife Expert"}},
    {"key": "flame", "name": "Ember",
     "css": "border-flame", "unlock": {"type": "badge", "name": "Daily Flame"}},
    {"key": "ice", "name": "Glacier",
     "css": "border-ice", "unlock": {"type": "badge", "name": "Daily Perfection"}},
    {"key": "rainbow", "name": "Aurora",
     "css": "border-rainbow", "unlock": {"type": "badge", "name": "Biome Master"}},
    {"key": "champion", "name": "Champion",
     "css": "border-champion", "unlock": {"type": "badge", "name": "Completionist"}},
    {"key": "moss", "name": "Moss",
     "css": "border-moss", "unlock": {"type": "level", "value": 4}},
    {"key": "copper", "name": "Copper",
     "css": "border-copper", "unlock": {"type": "level", "value": 6}},
    {"key": "frost", "name": "Frost",
     "css": "border-frost", "unlock": {"type": "level", "value": 9}},
    {"key": "rose", "name": "Rose",
     "css": "border-rose", "unlock": {"type": "badge", "name": "Comeback Kid"}},
    {"key": "ocean", "name": "Ocean",
     "css": "border-ocean", "unlock": {"type": "badge", "name": "Ocean Protector"}},
    {"key": "violet", "name": "Violet",
     "css": "border-violet", "unlock": {"type": "badge", "name": "Daily Sage"}},
    {"key": "sunset", "name": "Sunset",
     "css": "border-sunset", "unlock": {"type": "level", "value": 12}},
    {"key": "graphite", "name": "Graphite",
     "css": "border-graphite", "unlock": {"type": "level", "value": 13}},
    {"key": "mint", "name": "Mint",
     "css": "border-mint", "unlock": {"type": "level", "value": 14}},
    {"key": "amber", "name": "Amber",
     "css": "border-amber", "unlock": {"type": "badge", "name": "Weekend Warrior"}},
    {"key": "coral", "name": "Coral",
     "css": "border-coral", "unlock": {"type": "badge", "name": "Comeback King"}},
    {"key": "galaxy", "name": "Galaxy",
     "css": "border-galaxy", "unlock": {"type": "badge", "name": "XP Titan"}},
]


DEFAULT_AVATAR = "panda"
DEFAULT_BORDER = "none"

# XP awarded once for filling every sticker in a biome album.
ALBUM_REWARD_XP = 100


def _is_unlocked(reward, level, badge_names):

    unlock = reward["unlock"]

    if unlock["type"] == "default":
        return True

    if unlock["type"] == "level":
        return level >= unlock["value"]

    if unlock["type"] == "badge":
        return unlock["name"] in badge_names

    return False


def _unlock_label(reward):

    unlock = reward["unlock"]

    if unlock["type"] == "default":
        return "Available from the start"

    if unlock["type"] == "level":
        return f"Reach Level {unlock['value']}"

    return f"Earn the {unlock['name']} badge"


BADGE_DESCRIPTIONS = {
    badge["name"]: badge["description"]
    for badge in BADGE_CATALOG
}


def _unlock_url(reward):

    unlock = reward["unlock"]

    if unlock["type"] == "badge":
        return f"/badges#badge-{unlock['name'].lower().replace(' ', '-')}"

    return None


def _unlock_title(reward):

    unlock = reward["unlock"]

    if unlock["type"] == "badge":
        description = BADGE_DESCRIPTIONS.get(unlock["name"], "")
        return f"{unlock['name']} badge — {description}".strip(" —")

    if unlock["type"] == "level":
        return f"Unlocks at Level {unlock['value']}"

    return None


def get_reward_overview(user_id):

    user = get_user_by_id(user_id)
    progress = get_progress(user_id)

    level = get_level_info(progress.score)["level"] if progress else 1
    badge_names = {
        row.badge_name
        for row in get_user_badges(user_id)
    }

    selected_avatar = (user.avatar if user and user.avatar else DEFAULT_AVATAR)
    selected_border = (user.border if user and user.border else DEFAULT_BORDER)

    avatars = [
        {
            **reward,
            "earned": _is_unlocked(reward, level, badge_names),
            "selected": reward["key"] == selected_avatar,
            "unlock_label": _unlock_label(reward),
            "unlock_url": _unlock_url(reward),
            "unlock_title": _unlock_title(reward),
        }
        for reward in AVATARS
    ]

    borders = [
        {
            **reward,
            "earned": _is_unlocked(reward, level, badge_names),
            "selected": reward["key"] == selected_border,
            "unlock_label": _unlock_label(reward),
            "unlock_url": _unlock_url(reward),
            "unlock_title": _unlock_title(reward),
        }
        for reward in BORDERS
    ]

    return {
        "avatars": avatars,
        "borders": borders,
        "selected_avatar": selected_avatar,
        "selected_border": selected_border,
        "unlocked_avatars": sum(1 for a in avatars if a["earned"]),
        "unlocked_borders": sum(1 for b in borders if b["earned"]),
        "level": level,
    }


def get_active_cosmetics(user_id):
    """Return the avatar image and border CSS class for the current user."""

    if not user_id:
        return None

    overview = get_reward_overview(user_id)

    avatar = next(
        (a for a in overview["avatars"] if a["selected"] and a["earned"]),
        next(a for a in overview["avatars"] if a["key"] == DEFAULT_AVATAR),
    )

    border = next(
        (b for b in overview["borders"] if b["selected"] and b["earned"]),
        next(b for b in overview["borders"] if b["key"] == DEFAULT_BORDER),
    )

    return {
        "avatar": avatar,
        "border": border,
    }


def is_unlocked(user_id, reward_type, key):

    overview = get_reward_overview(user_id)

    collection = overview["avatars"] if reward_type == "avatar" else overview["borders"]

    return any(
        reward["key"] == key and reward["earned"]
        for reward in collection
    )


def get_level_unlocks(level):
    """Names of cosmetics that unlock at exactly the given level."""

    unlocks = []

    for reward in AVATARS:
        if reward["unlock"]["type"] == "level" and reward["unlock"]["value"] == level:
            unlocks.append(f"{reward['name']} avatar")

    for reward in BORDERS:
        if reward["unlock"]["type"] == "level" and reward["unlock"]["value"] == level:
            unlocks.append(f"{reward['name']} border")

    return unlocks
