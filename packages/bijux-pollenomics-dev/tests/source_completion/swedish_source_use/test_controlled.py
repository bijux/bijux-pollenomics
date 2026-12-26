"""A scoped public export with withheld rights must not disclose input values."""

import json

from bijux_pollenomics_dev.source_completion.swedish_source_use.controlled import (
    run_controlled_export,
)


def test_controlled_internal_and_redacted_public_surfaces() -> None:
    receipt, surfaces, private_result = run_controlled_export()
    assert private_result == 864209764
    assert receipt["synthetic_only"] is True
    assert receipt["actual_source_permissions_assessed"] is False
    assert receipt["public_status"] == "withheld"
    assert set(surfaces) == {
        "status.csv",
        "summary.svg",
        "thumbnail.svg",
        "card.html",
        "map.geojson",
        "embedded.json",
        "archive-metadata.json",
        "release.txt",
    }
    assert all(count == 0 for count in receipt["leak_counts"].values())
    assert json.loads(surfaces["map.geojson"])["features"] == []
    assert json.loads(surfaces["embedded.json"]) == {
        "status": "withheld",
        "value": None,
    }
