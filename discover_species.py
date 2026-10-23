"""Discover candidate species from Wikidata.

Wikidata lists an IUCN status for many species, which lets us find
Critically Endangered, Endangered and Vulnerable animals without the IUCN
Red List API's missing bulk endpoint. Candidates are ranked by how many
Wikimedia projects link to them, a rough popularity signal that favours
recognisable species.

Writes data/species_candidates.json for the enrichment step:

    python discover_species.py
"""

import json
import os
from datetime import date

import requests


SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"

USER_AGENT = (
    "wildlife-compare/1.0 "
    "(educational project; species data pipeline)"
)

# Wikidata items for the three IUCN categories the game scores.
STATUS_CODES = {
    "Q219127": "CR",
    "Q96377276": "EN",
    "Q278113": "VU"
}

CANDIDATE_LIMIT = 300

OUTPUT_PATH = os.path.join("data", "species_candidates.json")


QUERY = """
SELECT ?taxon ?taxonName ?status ?links WHERE {
  VALUES ?status { wd:Q219127 wd:Q96377276 wd:Q278113 }
  ?taxon wdt:P141 ?status ;
         wdt:P225 ?taxonName ;
         wdt:P105 wd:Q7432 ;
         wikibase:sitelinks ?links .
}
ORDER BY DESC(?links)
LIMIT %d
""" % CANDIDATE_LIMIT


def fetch_candidates():
    response = requests.get(
        SPARQL_ENDPOINT,
        params={"query": QUERY, "format": "json"},
        headers={"User-Agent": USER_AGENT},
        timeout=90
    )

    response.raise_for_status()

    return response.json()["results"]["bindings"]


def build_candidates(bindings):
    seen = set()
    candidates = []

    for row in bindings:

        qid = row["taxon"]["value"].rsplit("/", 1)[-1]

        if qid in seen:
            continue

        status = STATUS_CODES.get(
            row["status"]["value"].rsplit("/", 1)[-1]
        )

        if not status:
            continue

        seen.add(qid)

        candidates.append({
            "wikidata_id": qid,
            "scientific_name": row["taxonName"]["value"],
            "wikidata_status": status,
            "wikidata_sitelinks": int(row["links"]["value"])
        })

    return candidates


def main():
    bindings = fetch_candidates()

    candidates = build_candidates(bindings)

    output = {
        "source": "Wikidata SPARQL",
        "retrieved": date.today().isoformat(),
        "note": (
            "Candidate species with a Wikidata IUCN status of CR/EN/VU,"
            " ranked by Wikimedia sitelinks. Not yet verified against the"
            " IUCN Red List API."
        ),
        "candidates": candidates
    }

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, ensure_ascii=False)

    print(f"Wrote {len(candidates)} candidates to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
