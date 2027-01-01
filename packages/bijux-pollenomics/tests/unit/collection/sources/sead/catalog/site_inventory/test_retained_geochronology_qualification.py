"""Account for geochronology uncertainty in the retained SEAD edition."""

from collections import Counter
import hashlib
import json
from pathlib import Path

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
    _geochronology_interval,
)


def test_retained_uncertainty_references_and_bounded_source_intervals() -> None:
    acquisition = Path(
        "data/sead/raw/acquisitions/sead-full-evidence-39bfff6a-ce80714e/payloads"
    )
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / acquisition).is_dir()
    )
    paths = {
        "geochronology": (
            "tbl_geochronology.json",
            "2d702ed777d0a5586e0d8d0c3e5a481516c844029023170797fad0a93920659f",
        ),
        "uncertainty": (
            "tbl_dating_uncertainty.json",
            "c26d76957028ac747fa26b77c0af6d038cbda10ed08599430f1f0f1a97d33503",
        ),
    }
    documents = {}
    for key, (filename, expected) in paths.items():
        payload = (repository / acquisition / filename).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == expected
        documents[key] = json.loads(payload)["rows"]
    records = documents["geochronology"]
    definitions = {
        row["dating_uncertainty_id"]: row for row in documents["uncertainty"]
    }
    assert len(records) == len({row["geochron_id"] for row in records}) == 87
    assert Counter(row["dating_uncertainty_id"] for row in records) == {
        None: 30,
        1: 43,
        3: 12,
        8: 2,
    }
    assert all(
        row["dating_uncertainty_id"] is None
        or row["dating_uncertainty_id"] in definitions
        for row in records
    )
    missing = [
        row
        for row in records
        if row["error_older"] is None or row["error_younger"] is None
    ]
    assert len(missing) == 11
    assert all(
        row["error_older"] is None and row["error_younger"] is None for row in missing
    )
    assert all(_geochronology_interval(row, bounded=True) is None for row in missing)
    limited = [row for row in records if row["dating_uncertainty_id"] == 3]
    assert definitions[3]["uncertainty"] == ">"
    assert all(
        _geochronology_interval(row, bounded=True, uncertainty_label=">") is None
        for row in limited
    )
    complete = [row for row in records if row not in missing]
    assert sum(row["error_older"] != row["error_younger"] for row in complete) == 3
