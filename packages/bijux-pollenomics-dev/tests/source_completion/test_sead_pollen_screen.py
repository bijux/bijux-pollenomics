"""Scientific refusal and source-integrity checks for the SEAD screen."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.sead_pollen_screen import (
    _parts,
    _reconcile_abundance,
    _refusal_reasons,
)


def test_pollen_word_cannot_promote_an_otherwise_dated_source_row() -> None:
    row = {
        "event_refusal_reason_codes": [],
        "chronology_link": {"eligible_claim_count": 1},
        "source_semantics": {"source_unit_id": 5},
    }

    assert _refusal_reasons(row) == ["dataset_name_does_not_certify_pollen_proxy"]


def test_partition_reader_rejects_changed_source_bytes(tmp_path: Path) -> None:
    source = tmp_path / "observations.json"
    original = json.dumps({"observations": [{"observation_id": "one"}]}).encode()
    digest = hashlib.sha256(original).hexdigest()
    source.write_bytes(original + b" ")
    document = {
        "partitioned_fields": {
            "observations": {
                "row_count": 1,
                "parts": [{"path": source.name, "sha256": digest, "row_count": 1}],
            }
        }
    }

    with pytest.raises(ValueError, match="source digest differs"):
        list(
            _parts(
                tmp_path, {source.name: {"sha256": digest}}, document, "observations"
            )
        )


def test_candidate_value_and_state_must_match_raw_abundance() -> None:
    raw: dict[int, dict[str, int | None]] = {972: {"abundance_id": 972, "abundance": 1}}
    candidate = {
        "source_table": "tbl_abundances",
        "source_record_id": "972",
        "source_row": raw[972].copy(),
        "source_value_field": "abundance",
        "source_value": 1,
        "source_value_state": "reported",
    }
    _reconcile_abundance(candidate, raw)

    candidate["source_value"] = 0
    with pytest.raises(ValueError, match="differs from raw source"):
        _reconcile_abundance(candidate, raw)
    candidate["source_value"] = 1
    candidate["source_value_state"] = "source_null"
    with pytest.raises(ValueError, match="state differs from raw source"):
        _reconcile_abundance(candidate, raw)

    raw[972]["abundance"] = None
    candidate["source_row"] = raw[972].copy()
    candidate["source_value"] = None
    _reconcile_abundance(candidate, raw)


def test_source_definitions_preserve_missing_and_unavailable_identities() -> None:
    from bijux_pollenomics_dev.source_completion.sead_pollen_screen import (
        _definition_fields,
    )

    methods = {
        8: {"method_name": "Plant macrofossil analyses", "description": "Native method"}
    }
    elements = {3: {"element_name": "Leaf", "element_description": "Native element"}}
    linked = _definition_fields(8, 3, methods, elements)
    assert linked["dataset_method_status"] == "linked"
    assert linked["dataset_method_description"] == "Native method"
    assert linked["abundance_element_status"] == "linked"
    assert linked["abundance_element_description"] == "Native element"
    missing = _definition_fields(8, None, methods, elements)
    assert missing["abundance_element_status"] == "not_reported"
    assert missing["abundance_element_name"] is None
    unavailable = _definition_fields(99, 77, methods, elements)
    assert unavailable["dataset_method_status"] == "definition_unavailable"
    assert unavailable["abundance_element_status"] == "definition_unavailable"
    with pytest.raises(ValueError, match="identity"):
        _definition_fields(True, 3, methods, elements)
    with pytest.raises(ValueError, match="identity"):
        _definition_fields(8, -1, methods, elements)


def test_retained_pollen_name_review_reconciles_source_method_and_element() -> None:
    from collections import Counter
    import csv
    import io

    from bijux_pollenomics_dev.source_completion.sead_pollen_screen import build_screen

    repository = Path(__file__).resolve().parents[4]
    report, csv_text = build_screen(repository / "data", include_methods=True)
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    assert len(rows) == report["candidate_observation_count"] == 2063
    assert report["pollen_named_dataset_count"] == 95
    assert Counter(row["dataset_method_id"] for row in rows) == {"8": 2063}
    assert Counter(row["abundance_element_status"] for row in rows) == {
        "linked": 1585,
        "not_reported": 478,
    }
    assert all(
        "dataset_name_does_not_certify_pollen_proxy" in row["refusal_reason_codes_json"]
        for row in rows
    )
    assert report["dataset_method_observation_counts"] == {"8": 2063}
    assert report["abundance_element_status_counts"] == {
        "linked": 1585,
        "not_reported": 478,
    }
    assert report["admitted_lra_sample_count"] == 0
    assert set(report["definition_source_sha256"]) == {
        "tbl_methods",
        "tbl_abundance_elements",
    }
