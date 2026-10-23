"""Verify and enrich Wikidata candidates with IUCN Red List data.

Reads data/species_candidates.json, checks each candidate against the
IUCN Red List API (the source of truth for status and taxonomy), keeps
only animals that IUCN currently lists as VU/EN/CR, maps each species to
one of the game's five biomes, and selects a balanced, notable shortlist.

Writes data/species_enriched.json:

    python enrich_species.py
"""

import json
import os
import time
from datetime import date

from seed import SPECIES

from app.services.iucn import get_assessment, get_taxon

from species_pipeline import english_common_name, pick_assessment


CANDIDATES_PATH = os.path.join("data", "species_candidates.json")
OUTPUT_PATH = os.path.join("data", "species_enriched.json")

# How many verified species to collect before stopping IUCN lookups.
VERIFY_LIMIT = 110

# How many verified species to pull assessment detail for before selecting.
DETAIL_LIMIT = 75

# IUCN asks for at least 0.5 seconds between calls.
API_DELAY = 0.6

NEW_SPECIES_TARGET = 30

# Roughly even split across the game's five biomes.
BIOME_TARGET = 6

# Avoid stacking many species from the same genus.
GENUS_LIMIT = 2

# A small manual override for species whose IUCN habitat list is ambiguous.
BIOME_OVERRIDES = {}


def species_key(scientific_name):
    """First two words of a name, lowercased (genus + species)."""

    return " ".join(
        scientific_name.split()[:2]
    ).lower()


def load_existing_keys():
    return {
        species_key(entry["scientific_name"])
        for entry in SPECIES
    }


def join_names(entries):
    names = [
        entry.get("description", {}).get("en")
        for entry in entries or []
    ]

    return "; ".join(name for name in names if name) or None


def map_biome(systems, habitats):
    """Best-effort mapping of IUCN systems/habitats to a game biome."""

    system_text = " ".join(systems or []).lower()
    habitat_text = " ".join(habitats or []).lower()

    if "freshwater" in system_text or "inland waters" in system_text:
        return "Freshwater"

    if "marine" in system_text:
        return "Ocean"

    counts = {
        "Forest": habitat_text.count("forest"),
        "Desert": habitat_text.count("desert"),
        "Grassland": (
            habitat_text.count("grassland")
            + habitat_text.count("savanna")
            + habitat_text.count("shrubland")
        )
    }

    best = max(counts, key=counts.get)

    if counts[best] == 0:
        return "Grassland"

    return best


def verify_candidate(candidate, existing_keys):
    """Look up one candidate in IUCN. Returns a record or None."""

    key = species_key(candidate["scientific_name"])

    if key in existing_keys:
        return None

    payload = get_taxon(candidate["scientific_name"])

    taxon = payload.get("taxon") or {}

    if taxon.get("kingdom_name") != "ANIMALIA":
        return None

    if taxon.get("subpopulation") or taxon.get("infrarank"):
        return None

    assessment = pick_assessment(payload.get("assessments") or [])

    if not assessment:
        return None

    status = assessment.get("red_list_category_code")

    if status not in ("VU", "EN", "CR"):
        return None

    return {
        "wikidata_id": candidate["wikidata_id"],
        "wikidata_status": candidate["wikidata_status"],
        "wikidata_sitelinks": candidate["wikidata_sitelinks"],
        "name": english_common_name(taxon),
        "scientific_name": taxon.get("scientific_name"),
        "status": status,
        "sis_id": taxon.get("sis_id"),
        "assessment_id": assessment.get("assessment_id"),
        "year_published": assessment.get("year_published"),
        "url": assessment.get("url"),
        "biome": None,
        "habitat": None,
        "threats": None,
        "conservation": None,
        "region": None,
        "population": None,
        "description": None,
        "fun_fact": None,
        "image": None
    }


def add_detail(record):
    """Attach assessment detail and the mapped biome to a record."""

    detail = get_assessment(record["assessment_id"])

    category = detail.get("red_list_category") or {}

    systems = [
        system["description"]["en"]
        for system in detail.get("systems") or []
    ]

    habitats = [
        habitat["description"]["en"]
        for habitat in detail.get("habitats") or []
    ]

    record["status"] = category.get("code") or record["status"]
    record["habitat"] = join_names(detail.get("habitats"))
    record["threats"] = join_names(detail.get("threats"))
    record["conservation"] = join_names(
        detail.get("conservation_actions")
    )
    record["region"] = join_names(detail.get("locations"))

    record["biome"] = BIOME_OVERRIDES.get(
        record["scientific_name"]
    ) or map_biome(systems, habitats)

    return record


def select_species(records):
    """Pick a biome-balanced, notable set, one genus at a time."""

    ordered = sorted(
        records,
        key=lambda record: record["wikidata_sitelinks"],
        reverse=True
    )

    selected = []
    chosen_ids = set()
    biome_counts = {}
    genus_counts = {}

    def genus_of(record):
        return record["scientific_name"].split()[0]

    def try_add(record, respect_biome):

        if record["scientific_name"] in chosen_ids:
            return

        if genus_counts.get(genus_of(record), 0) >= GENUS_LIMIT:
            return

        biome = record["biome"]

        if respect_biome and biome_counts.get(biome, 0) >= BIOME_TARGET:
            return

        selected.append(record)
        chosen_ids.add(record["scientific_name"])
        biome_counts[biome] = biome_counts.get(biome, 0) + 1
        genus_counts[genus_of(record)] = (
            genus_counts.get(genus_of(record), 0) + 1
        )

    for record in ordered:
        if len(selected) >= NEW_SPECIES_TARGET:
            break
        try_add(record, respect_biome=True)

    for record in ordered:
        if len(selected) >= NEW_SPECIES_TARGET:
            break
        try_add(record, respect_biome=False)

    return selected


def main():
    with open(CANDIDATES_PATH, encoding="utf-8") as handle:
        candidates = json.load(handle)["candidates"]

    existing_keys = load_existing_keys()

    verified = []

    print(f"Verifying {len(candidates)} candidates against IUCN...")

    for index, candidate in enumerate(candidates, start=1):

        if len(verified) >= VERIFY_LIMIT:
            break

        try:

            record = verify_candidate(candidate, existing_keys)

            if record:
                verified.append(record)

        except Exception as error:

            print(
                f"  x {candidate['scientific_name']}: {error}"
            )

        if index % 25 == 0:
            print(f"  ...{index} checked, {len(verified)} verified")

        time.sleep(API_DELAY)

    print(f"Verified {len(verified)} species. Fetching detail...")

    detailed = verified[:DETAIL_LIMIT]

    for record in detailed:

        try:
            add_detail(record)

        except Exception as error:

            print(f"  x detail {record['scientific_name']}: {error}")

        time.sleep(API_DELAY)

    verified = [
        record
        for record in detailed
        if record["biome"]
    ]

    selected = select_species(verified)

    output = {
        "source": "Wikidata discovery + IUCN Red List API v4 verification",
        "retrieved": date.today().isoformat(),
        "note": (
            "Status, taxonomy, habitat, threats, conservation and region"
            " are IUCN-verified. biome is a best-effort game mapping."
            " description, fun_fact, population and image need curation."
        ),
        "selected": selected,
        "verified_pool": verified
    }

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, ensure_ascii=False)

    print(
        f"\nSelected {len(selected)} species for the game"
        f" (pool of {len(verified)})."
    )

    for record in selected:
        print(
            f'  {record["status"]:<3} {record["biome"]:<11}'
            f' {record["scientific_name"]:<34} "{record["name"]}"'
        )


if __name__ == "__main__":
    main()
