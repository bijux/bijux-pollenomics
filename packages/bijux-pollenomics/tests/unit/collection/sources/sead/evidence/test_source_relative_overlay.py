"""Source-bound relative periods remain distinct from retained interpretations."""

from collections import Counter
from copy import deepcopy
import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.chronology_overlay import (
    reconcile_chronology_rows,
)
from bijux_pollenomics.collection.sources.sead.evidence.source_relative_overlay import (
    reconcile_source_relative_rows,
)
from bijux_pollenomics.reporting.map_document.evidence_projection.sead.chronology_overlay import (
    _canonical,
)
from bijux_pollenomics.reporting.map_document.evidence_projection.sead.models import (
    ClaimIndex,
)
from bijux_pollenomics.reporting.map_document.evidence_projection.sead.source_relative_overlay import (
    apply_source_relative_overlay,
)


def pair() -> tuple[dict[str, object], dict[str, object]]:
    old = {
        "chronology_claim_id": "claim:1",
        "claim_type": "relative_period",
        "source_site_id": "4519",
        "original_interval_orientation": "point",
        "source_age_value": {
            "relative_date_id": 47093,
            "relative_age_id": 659,
            "relative_age_label": "CAL_-550_AD",
            "relative_age_description": "Autocreated from bugs import",
            "normalized_period_label": "unmapped_period_label",
            "interval_source": "relative_age_bounds",
            "time_start_bp": 1400,
            "time_end_bp": 1400,
        },
    }
    new = deepcopy(old)
    new["original_interval_orientation"] = "unavailable"
    age = new["source_age_value"]
    assert isinstance(age, dict)
    age.update(
        {
            "source_age_bounds": {
                "cal_age_younger": 1400.0,
                "cal_age_older": None,
                "c14_age_younger": None,
                "c14_age_older": None,
            },
            "source_age_bounds_status": "calendar_partial",
            "interval_source": "unresolved",
            "time_start_bp": None,
            "time_end_bp": None,
        }
    )
    return old, new


def overlay(old: dict[str, object], new: dict[str, object]) -> dict[str, object]:
    changes = reconcile_source_relative_rows([old], [new], expected_count=1)
    return {
        "schema_version": "sead-historical-derived-chronology-overlay.v3",
        "claim_count": 1,
        "claim_id_set_sha256": hashlib.sha256(_canonical(["claim:1"])).hexdigest(),
        "changed_claim_count": len(changes),
        "changes": changes,
    }


def index(row: dict[str, object]) -> ClaimIndex:
    return ClaimIndex(rows=[row], by_site={"4519": [row]}, country_counts=Counter())


def test_source_bound_transition_preserves_retained_claim_and_hides_native_bounds() -> (
    None
):
    old, new = pair()
    original = deepcopy(old)
    with pytest.raises(ValueError, match="nonderived"):
        reconcile_chronology_rows([old], [new], expected_count=1)
    result = apply_source_relative_overlay(index(old), overlay(old, new)).rows[0]
    age = result["source_age_value"]
    assert isinstance(age, dict)
    assert age["time_start_bp"] is None and age["time_end_bp"] is None
    assert age["interval_source"] == "unresolved"
    assert age["relative_age_label"] == "CAL_-550_AD"
    assert "source_age_bounds" not in age and "source_age_bounds_status" not in age
    assert old == original


@pytest.mark.parametrize(
    "corruption",
    [
        "foreign_id",
        "foreign_site",
        "foreign_age",
        "duplicate",
        "missing",
        "bad_bounds",
        "bad_status",
        "bad_label",
        "bad_interval",
        "bad_orientation",
        "unpermitted_source",
        "invalid_status",
        "boolean_bounds",
    ],
)
def test_source_bound_producer_rejects_invalid_or_foreign_claims(
    corruption: str,
) -> None:
    old, new = pair()
    age = new["source_age_value"]
    assert isinstance(age, dict)
    rows = [new]
    if corruption == "foreign_id":
        new["chronology_claim_id"] = "claim:other"
    elif corruption == "foreign_site":
        new["source_site_id"] = "other"
    elif corruption == "foreign_age":
        age["relative_age_id"] = 999
    elif corruption == "duplicate":
        rows.append(deepcopy(new))
    elif corruption == "missing":
        rows = []
    elif corruption == "bad_bounds":
        age["source_age_bounds"] = {"cal_age_younger": 1400, "unexpected": 1}
    elif corruption == "bad_status":
        age["source_age_bounds_status"] = "calendar"
    elif corruption == "bad_label":
        age["normalized_period_label"] = "iron_age"
    elif corruption == "bad_interval":
        age["time_start_bp"] = 1400
    elif corruption == "bad_orientation":
        new["original_interval_orientation"] = "point"
    elif corruption == "invalid_status":
        age["source_age_bounds"] = {"cal_age_younger": 1400, "unexpected": 1}
        age["source_age_bounds_status"] = "invalid"
    elif corruption == "boolean_bounds":
        age["source_age_bounds"] = {"cal_age_younger": True}
        age["source_age_bounds_status"] = "invalid"
    else:
        original_age = old["source_age_value"]
        assert isinstance(original_age, dict)
        original_age["interval_source"] = "different"
    with pytest.raises(ValueError):
        reconcile_source_relative_rows([old], rows, expected_count=1)


@pytest.mark.parametrize(
    "corruption", ["omitted", "duplicate", "foreign", "source", "bounds", "schema"]
)
def test_reader_rejects_incomplete_or_unowned_overlays(corruption: str) -> None:
    old, new = pair()
    patch = overlay(old, new)
    changes = patch["changes"]
    assert isinstance(changes, list)
    if corruption == "omitted":
        changes.clear()
        patch["changed_claim_count"] = 0
    elif corruption == "duplicate":
        changes.append(deepcopy(changes[0]))
        patch["changed_claim_count"] = 2
    elif corruption == "foreign":
        changes[0]["chronology_claim_id"] = "claim:other"
    elif corruption == "source":
        changes[0]["source_claim_sha256"] = "0" * 64
    elif corruption == "bounds":
        changes[0]["source_relative_fields"]["source_age_bounds_status"] = "calendar"
    else:
        patch["schema_version"] = "sead-historical-derived-chronology-overlay.v2"
    with pytest.raises(ValueError):
        apply_source_relative_overlay(index(old), patch)


def test_reader_rejects_a_source_transition_even_when_retained_hash_matches() -> None:
    old, new = pair()
    patch = overlay(old, new)
    age = old["source_age_value"]
    assert isinstance(age, dict)
    age["interval_source"] = "foreign"
    changes = patch["changes"]
    assert isinstance(changes, list)
    changes[0]["source_claim_sha256"] = hashlib.sha256(_canonical(old)).hexdigest()
    with pytest.raises(ValueError, match="transition"):
        apply_source_relative_overlay(index(old), patch)


def test_source_bound_and_marked_relative_modes_are_explicit_and_exclusive(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.reporting.map_document.evidence_projection.sead.chronology_overlay import (
        HistoricalChronologyRequest,
    )

    with pytest.raises(ValueError, match="request differs"):
        HistoricalChronologyRequest(
            tmp_path,
            "0" * 64,
            allow_source_bound_relative=True,
            allow_marked_relative_source=True,
        )
    with pytest.raises(ValueError, match="request differs"):
        HistoricalChronologyRequest(
            tmp_path,
            "0" * 64,
            allow_source_bound_relative=1,  # type: ignore[arg-type]
        )
