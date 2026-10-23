import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
IMAGE_DIR = ROOT / "app" / "static" / "images" / "species"
ATTRIBUTION_PATH = ROOT / "data" / "attribution.json"


def test_every_species_image_has_attribution():
    images = {
        path.name
        for path in IMAGE_DIR.glob("*.jpg")
    }

    attribution = json.loads(
        ATTRIBUTION_PATH.read_text(encoding="utf-8")
    )

    credited = {
        entry["file"]
        for entry in attribution["images"]
    }

    assert images - credited == set()
    assert len(credited) == len(attribution["images"])


def test_attribution_entries_have_required_fields():
    attribution = json.loads(
        ATTRIBUTION_PATH.read_text(encoding="utf-8")
    )

    for entry in attribution["images"]:
        assert entry["name"]
        assert entry["file"]
        assert entry["license"]
        assert entry["page_url"].startswith("https://")
