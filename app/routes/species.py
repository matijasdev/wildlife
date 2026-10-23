from flask import (
    Blueprint,
    make_response,
    render_template,
    request,
    session
)

from app.queries.biomes import BIOMES
from app.queries.game_history import get_discovered_species_ids
from app.queries.species_visits import (
    get_visited_species_ids,
    mark_species_visited
)

from app.services.badges import check_badges
from app.services.stickers import (
    get_collected_species_ids,
    get_sticker_sources
)

from app.queries.species import (
    get_species_by_id,
    get_all_species,
    get_species_locations
)

from app.services.conservation import get_status_info

species_page = Blueprint("species", __name__)


def get_discovered(user_id):

    if not user_id:
        return set()

    return get_discovered_species_ids(user_id)


MAP_WIDTH = 360.0
CLUSTER_DISTANCE = 6.0


def marker_distance(x1, y1, x2, y2):

    # Distances are measured in map units (degrees) and wrap around the
    # antimeridian, so points near x=0 and x=360 are treated as adjacent.
    dx = abs(x1 - x2)
    dx = min(dx, MAP_WIDTH - dx)

    dy = y1 - y2

    return (dx * dx + dy * dy) ** 0.5


def build_range_markers(locations):

    # The base map is equirectangular over a 360x180 viewBox (1 unit per
    # degree), so longitude maps directly to x and latitude is flipped.
    # Points closer than CLUSTER_DISTANCE are merged into a single marker so
    # overlapping dots don't hide each other.
    markers = []

    for location in locations:

        x = location.lng + 180
        y = 90 - location.lat

        for marker in markers:

            if marker_distance(x, y, marker["x"], marker["y"]) <= CLUSTER_DISTANCE:

                marker["labels"].append(location.label)

                marker["x"] = (
                    marker["x"] * marker["count"] + x
                ) / (marker["count"] + 1)

                marker["y"] = (
                    marker["y"] * marker["count"] + y
                ) / (marker["count"] + 1)

                marker["count"] += 1

                break

        else:

            markers.append(
                {
                    "x": x,
                    "y": y,
                    "count": 1,
                    "labels": [location.label]
                }
            )

    return [
        {
            "x": round(marker["x"], 2),
            "y": round(marker["y"], 2),
            "label": ", ".join(marker["labels"])
        }
        for marker in markers
    ]


PER_PAGE = 24


@species_page.route("/species")
def explore():
    catalog = sorted(get_all_species(), key=lambda animal: animal.name)

    counts = {biome: 0 for biome in BIOMES}

    for animal in catalog:
        counts[animal.biome] = counts.get(animal.biome, 0) + 1

    selected_biome = request.args.get("biome", "")

    if selected_biome not in BIOMES:
        selected_biome = ""

    filtered = (
        [animal for animal in catalog if animal.biome == selected_biome]
        if selected_biome else catalog
    )

    total = len(filtered)

    total_pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)

    try:
        page = int(request.args.get("page", 1))
    except (TypeError, ValueError):
        page = 1

    page = min(max(page, 1), total_pages)

    start = (page - 1) * PER_PAGE

    animals = filtered[start:start + PER_PAGE]

    discovered_ids = get_discovered(
        session.get("user_id")
    )

    visited_ids = get_visited_species_ids(
        session.get("user_id")
    )

    seen_ids = set(
        session.get("seen_explore_species", [])
    )

    new_species_ids = {
        animal.id
        for animal in animals
        if animal.id not in visited_ids
        and animal.id not in seen_ids
    }

    session["seen_explore_species"] = sorted(
        seen_ids | {animal.id for animal in animals}
    )

    response = make_response(
        render_template(
            "explore.html",
            animals=animals,
            biomes=BIOMES,
            counts=counts,
            selected_biome=selected_biome,
            page=page,
            total_pages=total_pages,
            total=total,
            per_page=PER_PAGE,
            discovered_ids=discovered_ids,
            visited_ids=visited_ids,
            new_species_ids=new_species_ids
        )
    )

    response.headers["Cache-Control"] = (
        "no-store, no-cache, must-revalidate, max-age=0"
    )
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return response


@species_page.route("/species/<int:id>")
def detail(id):
    animal = get_species_by_id(id)

    user_id = session.get("user_id")

    discovered_ids = get_discovered(user_id)

    if animal.id not in discovered_ids:

        return render_template(
            "species_locked.html"
        ), 403

    sticker_collected = (
        animal.id in get_collected_species_ids(user_id)
        if user_id else False
    )

    sticker_sources = (
        get_sticker_sources(user_id, animal.id)
        if user_id else []
    )

    if user_id:

        mark_species_visited(user_id, animal.id)

        awarded = check_badges(user_id)

        new_badge_names = set(session.get("new_badge_names", []))
        new_badge_names.update(awarded)
        session["new_badge_names"] = sorted(new_badge_names)

    return render_template(
        "species.html",
        animal=animal,
        status_info=get_status_info(animal.status),
        sticker_collected=sticker_collected,
        sticker_sources=sticker_sources,
        range_markers=build_range_markers(
            get_species_locations(id)
        )
    )
