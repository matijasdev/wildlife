"""Shared helpers for the species data pipeline scripts.

Both ``build_species.py`` and ``enrich_species.py`` need to pick the latest
valid IUCN assessment and derive an English common name, so that logic
lives here once instead of being copied between the two scripts.
"""

# Categories that do not represent a usable Red List assessment.
SKIP_CATEGORIES = {None, "NE", "N/A", "NA"}


def pick_assessment(assessments):
    """Return the most recent assessment with a usable IUCN category."""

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


def english_common_name(taxon, fallback=None):
    """Return the taxon's English common name, or ``fallback`` if it has none."""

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
