"""IUCN Red List API v4 client.

Nothing in the running app calls this module yet. It backs the one-off
enrichment scripts (``fetch_iucn.py``, ``enrich_species.py``), which look
up species by scientific name and read their assessments.

IUCN rate limits its API and asks for at least 0.5 seconds between calls,
so requests retry on HTTP 429 with a backoff. Callers should still sleep
between calls.

Note: Red List data is published under CC BY-NC terms (non-commercial).
"""

import time

import requests

from app.config import Config


BASE_URL = "https://api.iucnredlist.org/api/v4"

# The categories the game scores, least to most threatened. IUCN uses
# many others (DD, EX, EW...) that the game does not include.
GAME_STATUSES = ("LC", "NT", "VU", "EN", "CR")

MAX_RETRIES = 5


def auth_headers():
    return {
        "Authorization": f"Bearer {Config.IUCN_API_KEY}"
    }


def _get(path, params=None):
    """GET a JSON endpoint, backing off if IUCN rate-limits us."""

    response = None

    for attempt in range(MAX_RETRIES):

        response = requests.get(
            f"{BASE_URL}{path}",
            params=params,
            headers=auth_headers(),
            timeout=15
        )

        if response.status_code == 429:

            retry_after = response.headers.get("Retry-After")

            delay = (
                int(retry_after)
                if retry_after and retry_after.isdigit()
                else 2 ** attempt
            )

            time.sleep(max(delay, 1))

            continue

        response.raise_for_status()

        return response.json()

    response.raise_for_status()

    return None


def parse_scientific_name(scientific_name):
    """Split "Genus species [subspecies]" into its parts.

    "ssp." markers are ignored, so "Panthera pardus ssp. orientalis"
    yields (Panthera, pardus, orientalis).
    """

    parts = [
        part
        for part in scientific_name.split()
        if part.lower() != "ssp."
    ]

    genus = parts[0] if len(parts) > 0 else None
    species = parts[1] if len(parts) > 1 else None
    infra = parts[2] if len(parts) > 2 else None

    return genus, species, infra


def get_taxon(scientific_name):
    """Return IUCN's taxon lookup payload for a scientific name."""

    genus, species, infra = parse_scientific_name(scientific_name)

    params = {
        "genus_name": genus,
        "species_name": species
    }

    if infra:
        params["infra_name"] = infra

    return _get("/taxa/scientific_name", params)


def get_assessment(assessment_id):
    """Return a single IUCN assessment by id."""

    return _get(f"/assessment/{assessment_id}")
