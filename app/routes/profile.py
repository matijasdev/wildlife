from flask import (
    Blueprint,
    make_response,
    redirect,
    render_template,
    request,
    session
)


from app.queries.biomes import BIOMES, get_biomes

from app.queries.progress import get_progress, update_progress

from app.queries.users import get_user_by_id, set_user_cosmetics

from app.queries.tasks import get_claimed_keys, record_claim

from app.services.conservation import get_status_info

from app.services.rewards import (
    ALBUM_REWARD_XP,
    get_reward_overview,
    get_active_cosmetics,
    is_unlocked
)

from app.services.badges import (
    BADGE_CATALOG,
    check_badges,
    get_badge_overview_by_category,
    get_badge_preview
)
from app.queries.badges import get_user_badges
from app.services.achievements import (
    get_achievements_overview,
    get_achievement_preview
)

from app.services.levels import get_level_info
from app.services.stickers import get_collected_species_ids

from app.services.auth_guard import login_required

from app.queries.daily_history import (
    get_daily_numbers,
    get_daily_attempt_numbers
)
from app.services.daily import get_daily_streak
from app.queries.game_history import (
    get_discovered_species,
    get_discovered_species_ids,
    get_game_stats,
    get_recent_games,
    get_accuracy_by_biome
)
from app.queries.species import get_all_species, get_species_by_id
from app.services.population import format_population


STATUS_ORDER = ["CR", "EN", "VU", "NT", "LC"]

DISCOVERY_MILESTONES = [10, 25, 40, 50, 75, 100, 125, 150]

RANK_TIERS = [
    (1, "Field Assistant"),
    (3, "Field Naturalist"),
    (5, "Wildlife Tracker"),
    (7, "Conservation Ranger"),
    (9, "Species Guardian"),
    (11, "Legend of the Wild"),
    (15, "Wildlife Sage"),
    (20, "Ecosystem Keeper"),
    (25, "Biosphere Steward"),
    (30, "Planet Guardian"),
    (35, "Earth Warden"),
    (40, "Wild Legacy"),
    (45, "Naturalist Prime"),
    (50, "Mythic Naturalist"),
    (51, "Wildlife Immortal"),
    (60, "Ecosystem Legend"),
    (70, "Planet Steward"),
    (80, "Earthkeeper"),
    (90, "Naturalist Eternal"),
    (100, "One with the Wild")
]
def rank_title(level):

    title = RANK_TIERS[0][1]

    for minimum_level, name in RANK_TIERS:

        if level >= minimum_level:
            title = name

    return title


BIOME_ICONS = {
    "Forest": "tree",
    "Ocean": "wave",
    "Grassland": "grass",
    "Freshwater": "droplet",
    "Mountains": "mountain",
    "Coastal": "shell",
    "Desert": "sun"
}

BIOME_TAGLINES = {
    "Forest": "Canopy, woodland, and jungle species",
    "Ocean": "Open water, reef, and deep-sea species",
    "Grassland": "Savanna, prairie, and steppe species",
    "Freshwater": "River, lake, and wetland species",
    "Mountains": "Highland, alpine, and cliff species",
    "Coastal": "Shoreline, island, and seabird species",
    "Desert": "Arid, sandy, and dryland species"
}

BIOME_GUIDES = {
    "Forest": {
        "intro": "Forest albums move from the canopy to the forest floor, linking primates, cats and pangolins through the same shrinking habitat.",
        "note": "Start with the canopy specialists and pangolins; they often have the smallest remaining ranges."
    },
    "Ocean": {
        "intro": "Ocean albums travel from reefs to open water, where fishing pressure and bycatch shape survival.",
        "note": "Compare reef residents with open-ocean travelers to see how their threats differ."
    },
    "Grassland": {
        "intro": "Grassland albums follow grazers and predators that need large, connected ranges.",
        "note": "Watch for species affected by habitat conversion and human-wildlife conflict."
    },
    "Freshwater": {
        "intro": "Freshwater albums cover rivers, lakes and wetlands, some of the most threatened habitats on Earth.",
        "note": "Notice how many species are limited to a single river or lake system."
    },
    "Mountains": {
        "intro": "Mountain albums collect species adapted to cold, thin air and steep terrain.",
        "note": "Higher-elevation specialists have fewer places to move as the climate warms."
    },
    "Coastal": {
        "intro": "Coastal albums cover shorelines, islands and shallow seas where land and water meet.",
        "note": "Island and shoreline nesters are especially vulnerable to introduced predators and rising seas."
    },
    "Desert": {
        "intro": "Desert albums show how life adapts to scarce water, extreme heat and wide open ground.",
        "note": "Water dependence is the thread connecting these species."
    }
}

STATUS_GUIDES = {
    "CR": "Critically Endangered: extremely high risk of extinction in the wild.",
    "EN": "Endangered: very high risk of extinction in the wild.",
    "VU": "Vulnerable: high risk of extinction in the wild.",
    "NT": "Near Threatened: close to qualifying for a threatened category.",
    "LC": "Least Concern: currently evaluated as lower risk."
}


def build_journal(catalog, sticker_ids, claimed_albums):

    by_biome = {biome: [] for biome in BIOMES}

    for animal in catalog:
        by_biome.setdefault(animal.biome, []).append(animal)

    journal = []

    for biome in BIOMES:

        items = sorted(
            by_biome.get(biome, []),
            key=lambda animal: animal.name
        )

        collected = sum(
            1 for animal in items
            if animal.id in sticker_ids
        )

        total = len(items)

        status_groups = []

        for status in STATUS_ORDER:

            status_items = [
                animal for animal in items
                if animal.status == status
            ]

            if not status_items:
                continue

            status_collected = sum(
                1 for animal in status_items
                if animal.id in sticker_ids
            )

            status_groups.append({
                "status": status,
                "name": get_status_info(status)["name"],
                "guide": STATUS_GUIDES.get(status, ""),
                "items": status_items,
                "collected": status_collected,
                "total": len(status_items),
                "complete": status_collected == len(status_items)
            })

        journal.append({
            "biome": biome,
            "items": items,
            "collected": collected,
            "total": total,
            "complete": bool(total) and collected == total,
            "claimed": f"album_{biome}" in claimed_albums,
            "reward": ALBUM_REWARD_XP,
            "status_groups": status_groups
        })

    return journal, by_biome


def build_field_notes(animal):
    """Use the fullest existing summary, then add size/lifespan for short ones."""

    about = (animal.about or "").strip()
    description = (animal.description or "").strip()

    notes = description if len(description) > len(about) else about

    if len(notes) >= 180:
        return notes

    details = []

    size = (animal.size or "").strip()

    lifespan = (animal.lifespan or "").strip()

    if size:
        for prefix in ("Body ", "Length ", "Height ", "Wingspan ", "Shell "):
            if size.startswith(prefix):
                size = size[len(prefix):]
                break
        size = size.replace(" · ", " and ")
        details.append(f"Adults reach {size}.")

    if lifespan:
        if lifespan.startswith(("About ", "Up to ")):
            lifespan = lifespan[0].lower() + lifespan[1:]
        details.append(f"Typical lifespan is {lifespan}.")

    if len(notes) < 220:
        diet = (animal.diet or "").strip()
        if " · " in diet:
            diet = diet.split(" · ", 1)[1]
        if diet and diet.lower() not in notes.lower():
            details.append(f"It feeds on {diet.rstrip('.')}.")

    if details:
        notes = " ".join([notes, *details]).strip()

    return notes


def select_album(journal, requested_biome=""):

    active_album = next(
        (group for group in journal if group["biome"] == requested_biome),
        None
    )

    if not active_album:
        active_album = next(
            (group for group in journal if not group["complete"]),
            journal[0]
        )

    active_index = journal.index(active_album)

    return (
        active_album,
        active_index,
        journal[active_index - 1],
        journal[(active_index + 1) % len(journal)]
    )


profile = Blueprint(
    "profile",
    __name__
)



@profile.route("/progress")
@login_required
def progress():


    user_id = session["user_id"]

    daily_attempts = get_daily_attempt_numbers(user_id)

    daily_streak = get_daily_streak(daily_attempts)

    discovered_species = get_discovered_species(user_id)

    total_species = len(get_all_species())

    biomes = get_biomes(user_id)

    progress = get_progress(user_id)

    user = get_user_by_id(user_id)

    achievements_overview = get_achievements_overview(user_id)

    return render_template(

        "progress.html",

        username=user.username if user else "",

        biomes=biomes,

        biomes_explored=sum(
            1 for biome in biomes if biome.completed
        ),

        progress=progress,

        level=get_level_info(progress.score),

        stats=get_game_stats(user_id),

        recent_games=get_recent_games(user_id),

        badges_preview=get_badge_preview(user_id),

        badges_earned=len(get_user_badges(user_id)),

        badges_total=len(BADGE_CATALOG),

        daily_streak=daily_streak,

        discovered_species=discovered_species,

        total_species=total_species,

        discovered_percent=(
            round(discovered_species / total_species * 100)
            if total_species else 0
        ),

        achievements_preview=get_achievement_preview(
            user_id, achievements_overview
        ),

        achievements_complete=achievements_overview["complete"],

        achievements_total=achievements_overview["total"],

    )

@profile.route("/badges")
@login_required
def all_badges():

    user_id = session["user_id"]

    categories = get_badge_overview_by_category(user_id)

    earned = sum(category["earned"] for category in categories)
    total = sum(category["total"] for category in categories)

    new_badge_names = set(session.pop("new_badge_names", []))

    response = make_response(
        render_template(
            "badges.html",
            categories=categories,
            earned=earned,
            total=total,
            percent=round(earned / total * 100) if total else 0,
            new_badge_names=new_badge_names
        )
    )

    response.headers["Cache-Control"] = (
        "no-store, no-cache, must-revalidate, max-age=0"
    )
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return response


@profile.route("/achievements")
@login_required
def achievements():

    return render_template(
        "achievements.html",
        achievements=get_achievements_overview(session["user_id"])
    )


@profile.route("/profile")
@login_required
def settings():

    user_id = session["user_id"]

    user = get_user_by_id(user_id)

    progress = get_progress(user_id)

    level = get_level_info(progress.score)

    stats = get_game_stats(user_id)

    catalog = get_all_species()

    discovered_ids = get_discovered_species_ids(user_id)

    total_species = len(catalog)

    discovered = len(discovered_ids)

    accuracy = (
        round(stats.correct / stats.games * 100)
        if stats.games else 0
    )

    claimed_albums = get_claimed_keys(user_id, "album")

    sticker_ids = get_collected_species_ids(user_id)

    journal, by_biome = build_journal(
        catalog,
        sticker_ids,
        claimed_albums
    )

    status_rows = [
        {
            "key": status,
            "name": get_status_info(status)["name"],
            "discovered": sum(
                1 for animal in catalog
                if animal.status == status
                and animal.id in discovered_ids
            ),
            "total": sum(
                1 for animal in catalog
                if animal.status == status
            )
        }
        for status in STATUS_ORDER
    ]

    accuracy_by_biome = get_accuracy_by_biome(user_id)

    biome_rows = []

    for biome in BIOMES:

        items = by_biome.get(biome, [])

        answers = accuracy_by_biome.get(biome, {})

        answered = answers.get("answers", 0)

        biome_rows.append({
            "biome": biome,
            "discovered": sum(
                1 for animal in items if animal.id in discovered_ids
            ),
            "total": len(items),
            "accuracy": (
                round(answers.get("correct", 0) / answered * 100)
                if answered else None
            )
        })

    milestones = [
        milestone
        for milestone in DISCOVERY_MILESTONES
        if milestone < total_species
    ] + [total_species]

    next_milestone = next(
        (milestone for milestone in milestones if milestone > discovered),
        total_species
    )

    remaining_biomes = [
        row for row in biome_rows
        if row["total"] > row["discovered"]
    ]

    focus_biome = (
        max(
            remaining_biomes,
            key=lambda row: (
                row["discovered"] / row["total"]
                if row["total"] else 0
            )
        )
        if remaining_biomes else None
    )

    daily_attempts = get_daily_attempt_numbers(user_id)

    daily_streak = get_daily_streak(daily_attempts)

    goals = []

    if level["next_level_score"] is not None:
        goals.append({
            "label": "Reach level " + str(level["level"] + 1),
            "detail": str(
                level["next_level_score"] - level["score"]
            ) + " XP to go",
            "percent": level["percent"]
        })

    if next_milestone > discovered:
        goals.append({
            "label": "Discover " + str(next_milestone) + " species",
            "detail": str(next_milestone - discovered) + " to go",
            "percent": round(discovered / next_milestone * 100)
        })

    if focus_biome:
        goals.append({
            "label": "Complete " + focus_biome["biome"],
            "detail": str(
                focus_biome["total"] - focus_biome["discovered"]
            ) + " species left",
            "percent": round(
                focus_biome["discovered"] / focus_biome["total"] * 100
            )
        })

    goals.sort(key=lambda goal: goal["percent"], reverse=True)

    return render_template(
        "profile.html",
        username=user.username if user else "",
        is_guest=bool(user.is_guest) if user else False,
        joined=(
            user.created_at.strftime("%b %Y")
            if user and user.created_at else None
        ),
        rank=rank_title(level["level"]),
        level=level,
        progress=progress,
        stats=stats,
        accuracy=accuracy,
        discovered=discovered,
        discovered_ids=discovered_ids,
        total_species=total_species,
        discovered_percent=(
            round(discovered / total_species * 100)
            if total_species else 0
        ),
        journal=journal,
        journal_complete=sum(
            1 for group in journal if group["complete"]
        ),
        biome_icons=BIOME_ICONS,
        status_rows=status_rows,
        biome_rows=biome_rows,
        goals=goals,
        daily_streak=daily_streak,
        badges_earned=len(get_user_badges(user_id)),
        badges_total=len(BADGE_CATALOG),
        cosmetics=get_active_cosmetics(user_id)
    )


@profile.route("/profile/journal")
@login_required
def field_journal():

    user_id = session["user_id"]

    catalog = get_all_species()

    sticker_ids = get_collected_species_ids(user_id)

    claimed_albums = get_claimed_keys(user_id, "album")

    journal, _by_biome = build_journal(
        catalog,
        sticker_ids,
        claimed_albums
    )

    active_album, active_index, previous_album, next_album = select_album(
        journal,
        request.args.get("biome", "")
    )

    return render_template(
        "journal.html",
        journal=journal,
        active_album=active_album,
        active_index=active_index,
        previous_album=previous_album,
        next_album=next_album,
        biome_icons=BIOME_ICONS,
        biome_taglines=BIOME_TAGLINES,
        biome_guides=BIOME_GUIDES,
        collected=len(sticker_ids),
        sticker_ids=sticker_ids,
        total_species=len(catalog),
        album_flash=session.pop("album_flash", None)
    )


@profile.route("/profile/journal/<int:species_id>")
@login_required
def journal_entry(species_id):

    user_id = session["user_id"]

    sticker_ids = get_collected_species_ids(user_id)

    if species_id not in sticker_ids:

        session["album_flash"] = (
            "Collect this sticker through achievements or a completed biome."
        )

        return redirect("/profile/journal#journal")

    animal = get_species_by_id(species_id)

    if not animal:

        return redirect("/profile/journal#journal")

    return render_template(
        "journal_entry.html",
        animal=animal,
        field_notes=build_field_notes(animal),
        population=format_population(animal.population),
        status_info=get_status_info(animal.status),
        biome_icons=BIOME_ICONS
    )


@profile.route("/profile/customize")
@login_required
def customize():

    user_id = session["user_id"]

    return render_template(
        "customize.html",
        rewards=get_reward_overview(user_id),
        cosmetics=get_active_cosmetics(user_id),
        level=get_level_info(get_progress(user_id).score)
    )


@profile.route("/profile/album/claim", methods=["POST"])
@login_required
def claim_album():

    user_id = session["user_id"]

    biome = request.form.get("biome", "")

    if biome not in BIOMES:

        return redirect("/profile/journal#journal")

    album_url = f"/profile/journal?biome={biome}#journal"

    sticker_ids = get_collected_species_ids(user_id)

    album_species = [
        animal for animal in get_all_species()
        if animal.biome == biome
    ]

    if (
        not album_species
        or any(animal.id not in sticker_ids for animal in album_species)
    ):

        session["album_flash"] = (
            "Collect every sticker in this album before claiming it."
        )

        return redirect(album_url)

    if not record_claim(user_id, f"album_{biome}", "album"):

        session["album_flash"] = "That album reward was already claimed."
        return redirect(album_url)

    progress = get_progress(user_id)

    update_progress(
        user_id,
        max(progress.score, 0) + ALBUM_REWARD_XP,
        progress.current_streak
    )

    check_badges(user_id)

    session["album_flash"] = (
        f"{biome} album complete! +{ALBUM_REWARD_XP} XP"
    )

    return redirect(album_url)


@profile.route("/profile/cosmetics", methods=["POST"])
@login_required
def choose_cosmetics():

    user_id = session["user_id"]

    avatar = request.form.get("avatar")
    border = request.form.get("border")

    if avatar and is_unlocked(user_id, "avatar", avatar):
        set_user_cosmetics(user_id, avatar=avatar)

    if border and is_unlocked(user_id, "border", border):
        set_user_cosmetics(user_id, border=border)

    return redirect("/profile/customize")
