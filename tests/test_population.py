from app.services.population import format_population


def test_population_unknown_returns_none():
    assert format_population(None) is None
    assert format_population("Unknown") is None
    assert format_population("Unknown: (unknown)") is None


def test_population_cleans_prefix_and_suffix():
    result = format_population("unknown; 1,200 mature individuals (decreasing).")

    assert result == {
        "text": "1,200 mature individuals",
        "trend": "decreasing",
        "trend_label": "(decreasing).",
    }


def test_population_capitalizes_first_letter():
    result = format_population("fewer than 100 adults")

    assert result["text"] == "Fewer than 100 adults"
    assert result["trend"] is None
