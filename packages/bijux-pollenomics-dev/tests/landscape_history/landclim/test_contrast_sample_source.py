"""Native source identity for the bounded Bökesjön endpoint example."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim import contrast_sample_source


def test_bokesjon_point_roster_is_joined_to_native_owners() -> None:
    root = Path(__file__).resolve().parents[5]
    result = contrast_sample_source.bokesjon_membership(root)
    assert result["roster"] == {
        "neotoma:54001:552391:38422": 10,
        "neotoma:54001:552390:38422": 59,
    }
    assert result["age_bounds"] == "not_reported" and result["collection_date"] is None
    assert [event["lower_bp"] for event in result["endpoint_events"]] == [
        -89,
        -40,
        11,
        60,
    ]


def test_revised_source_bytes_are_not_admitted(tmp_path: Path) -> None:
    path = tmp_path / "source.json"
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="identity differs"):
        contrast_sample_source._read(
            tmp_path, "source.json", contrast_sample_source.RAW_SHA256
        )
