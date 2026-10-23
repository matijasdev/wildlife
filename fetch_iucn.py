"""Fetch IUCN Red List data for the game's species (one-off enrichment).

Run from the project root:

    python fetch_iucn.py

The script reads the scientific names in ``seed.py`` and writes
``data/iucn_species.json`` with the fields IUCN can supply (official
common name, status, habitat, threats, conservation actions and range).
Fields IUCN does not provide (description, fun_fact, image, a numeric
population) are left null for manual curation.

This only produces a reference file. It never touches the database.
"""

import json
import os
from datetime import date

import requests

from seed import SPECIES

from app.services.iucn import (
    GAME_STATUSES,
    get_assessment,
    get_taxon
)


OUTPUT_PATH = os.path.join("data", "iucn_species.json")


# Values IUCN uses for taxa that have not been assessed.
SKIP_CATEGORIES = {None, "NE", "N/A"}


def pick_assessment(assessments):
    """Return the most recent meaningful assessment, or None."""

    valid = [
        assessment
        for assessment in assessments
        if assessment.get("red_list_category_code") not in SKIP_CATEGORIES
    ]

    if not valid:
        return None

    latest = [
        assessment
        for assessment in valid
        if assessment.get("latest")
    ]

    pool = latest or valid

    return max(
        pool,
        key=lambda assessment: (
            assessment.get("year_published") or "",
            assessment.get("assessment_date") or ""
        )
    )


def english_common_name(taxon, fallback):
    """Return the main English common name, or the first English one."""

    names = taxon.get("common_names") or []

    main = [
        entry["name"]
        for entry in names
        if entry.get("main") and entry.get("language") == "eng"
    ]

    if main:
        return main[0]

    english = [
        entry["name"]
        for entry in names
        if entry.get("language") == "eng"
    ]

    return english[0] if english else fallback


def join_names(entries):
    """Join a list of IUCN classification entries into one string."""

    names = [
        entry.get("description", {}).get("en")
        for entry in entries or []
    ]

    return "; ".join(name for name in names if name) or None


def build_record(seed_species, taxon_payload, matched_at):
    taxon = taxon_payload["taxon"]

    record = {
        "seed_name": seed_species["name"],
        "seed_scientific_name": seed_species["scientific_name"],
        "name": english_common_name(taxon, seed_species["name"]),
        "scientific_name": taxon["scientific_name"],
        "status": None,
        "habitat": None,
        "threats": None,
        "conservation": None,
        "region": None,
        "population": None,
        "description": None,
        "fun_fact": None,
        "image": None,
        "iucn": {
            "sis_id": taxon.get("sis_id"),
            "matched_at": matched_at
        }
    }

    assessment = pick_assessment(
        taxon_payload.get("assessments") or []
    )

    if not assessment:
        return record

    detail = get_assessment(assessment["assessment_id"])

    category = detail.get("red_list_category") or {}

    record["status"] = category.get("code")
    record["habitat"] = join_names(detail.get("habitats"))
    record["threats"] = join_names(detail.get("threats"))
    record["conservation"] = join_names(
        detail.get("conservation_actions")
    )
    record["region"] = join_names(detail.get("locations"))

    record["iucn"].update({
        "assessment_id": assessment["assessment_id"],
        "year_published": assessment.get("year_published"),
        "status_name": category.get("description", {}).get("en"),
        "population_trend": (
            detail.get("population_trend") or {}
        ).get("description", {}).get("en"),
        "systems": [
            system["description"]["en"]
            for system in detail.get("systems") or []
        ],
        "url": assessment.get("url")
    })

    if not any((record["habitat"], record["threats"], record["conservation"], record["region"])):
        record["iucn"]["note"] = (
            "The latest IUCN assessment has no structured"
            " habitat/threats/conservation data in the API."
        )

    return record


def fetch_species(seed_species):
    """Look up one species, falling back to species level if needed."""

    scientific_name = seed_species["scientific_name"]

    has_infra = len(scientific_name.split()) > 2

    try:

        payload = get_taxon(scientific_name)

        return build_record(
            seed_species,
            payload,
            "subspecies" if has_infra else "species"
        )

    except requests.RequestException:

        if not has_infra:
            raise

    # IUCN has no assessment for this subspecies, so use the species.
    species_name = " ".join(scientific_name.split()[:2])

    payload = get_taxon(species_name)

    record = build_record(seed_species, payload, "species_fallback")

    fallback_note = (
        f"IUCN has no assessment for subspecies '{scientific_name}';"
        f" showing species-level data for"
        f" '{payload['taxon']['scientific_name']}'."
    )

    existing = record["iucn"].get("note")

    record["iucn"]["note"] = (
        f"{existing} {fallback_note}".strip() if existing else fallback_note
    )

    return record


def main():
    records = []
    unmatched = []

    print(f"Fetching {len(SPECIES)} species from the IUCN Red List API...")

    for seed_species in SPECIES:

        try:

            record = fetch_species(seed_species)

        except Exception as error:

            unmatched.append({
                "name": seed_species["name"],
                "scientific_name": seed_species["scientific_name"],
                "error": str(error)
            })

            print(f"  x {seed_species['name']}: {error}")

            continue

        records.append(record)

        if record["status"] not in GAME_STATUSES:
            print(
                f"  ! {record['name']}: IUCN status"
                f" {record['status']} is outside VU/EN/CR"
            )

    output = {
        "source": "IUCN Red List API v4",
        "retrieved": date.today().isoformat(),
        "note": (
            "IUCN-backed fields only. description, fun_fact, image and a"
            " numeric population are null and need manual curation."
        ),
        "species": records,
        "unmatched": unmatched
    }

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, ensure_ascii=False)

    print(
        f"\nWrote {len(records)} species to {OUTPUT_PATH}"
    )

    if unmatched:
        print(f"{len(unmatched)} species could not be fetched.")


if __name__ == "__main__":
    main()
