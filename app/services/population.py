import re


UNKNOWN_PREFIX = re.compile(
    r"^unknown\s*[;:]\s*",
    re.IGNORECASE
)

UNKNOWN_SUFFIX = re.compile(
    r"\s*\(unknown\)\s*[.!]?\s*$",
    re.IGNORECASE
)

TREND_PATTERN = re.compile(
    r"\s*\((decreasing|increasing|stable)\)\s*([.!]?)\s*$",
    re.IGNORECASE
)


def format_population(value):
    """Remove unknown qualifiers and split the population trend.

    Returns a dict with the cleaned estimate, the trend name for styling
    and the original trend label, including any trailing punctuation.
    """

    if not value:
        return None

    text = UNKNOWN_PREFIX.sub("", value.strip())

    text = UNKNOWN_SUFFIX.sub("", text).strip()

    if not text or text.lower() == "unknown":
        return None

    if text[0].islower():
        text = text[0].upper() + text[1:]

    match = TREND_PATTERN.search(text)

    if not match:
        return {
            "text": text,
            "trend": None,
            "trend_label": None
        }

    trend = match.group(1).lower()

    return {
        "text": text[:match.start()].rstrip(),
        "trend": trend,
        "trend_label": f"({trend}){match.group(2)}"
    }
