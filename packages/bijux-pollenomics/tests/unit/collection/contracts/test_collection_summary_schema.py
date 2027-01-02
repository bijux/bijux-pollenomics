from __future__ import annotations

import argparse
import json
from pathlib import Path
import tempfile
import unittest

import pytest

from bijux_pollenomics.collection.contracts.summary import (
    validate_collection_summary_file,
    validate_collection_summary_payload,
)
from bijux_pollenomics.collection.workflow.materialization.reports import (
    initialize_source_counts,
)
from bijux_pollenomics.command_line.runtime.handlers import (
    run_validate_collection_summary,
)
from bijux_pollenomics.governance.repository_truth.metrics.counts import (
    _build_core_counts,
)


def _summary_with_counts() -> dict[str, object]:
    return {
        "generated_on": "2026-05-01",
        "output_root": "data",
        "version": "v62.0",
        "collected_sources": [],
        "source_output_roots": {},
        "source_metadata": {},
        "source_hashes": {},
        "source_provenance": {},
        "source_replacement_rules": {},
        "source_traceability": {},
        "contract_artifacts": {
            "source_family_contracts": "data/source_family_contracts.json",
            "source_family_evidence_stage_matrix": "data/source_family_evidence_stage_matrix.json",
            "source_spatiotemporal_posture_registry": "data/source_spatiotemporal_posture_registry.json",
            "source_fact_ownership_registry": "data/source_fact_ownership_registry.json",
            "evidence_artifact_contracts": "data/evidence_artifact_contracts.json",
        },
        "source_family_state_rows": [],
        "summary_path": "data/collection_summary.json",
        **initialize_source_counts(),
    }


@pytest.mark.parametrize("value", [None, False, "0", -1])
def test_cli_rejects_counts_rejected_by_truth_consumer(
    tmp_path: Path, value: object
) -> None:
    payload = _summary_with_counts()
    payload["landclim_site_count"] = value
    data = tmp_path / "data"
    data.mkdir()
    summary_path = data / "collection_summary.json"
    summary_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="landclim_site_count.*nonnegative integer"):
        run_validate_collection_summary(argparse.Namespace(summary_path=summary_path))
    with pytest.raises(ValueError, match="landclim_site_count.*nonnegative integer"):
        _build_core_counts(data, tmp_path / "docs", tmp_path / "report")


@pytest.mark.parametrize("field", sorted(initialize_source_counts()))
def test_validator_rejects_missing_producer_count(field: str) -> None:
    payload = _summary_with_counts()
    del payload[field]
    with pytest.raises(ValueError, match=field):
        validate_collection_summary_payload(payload)


@pytest.mark.parametrize("field", sorted(initialize_source_counts()))
def test_validator_rejects_invalid_producer_count(field: str) -> None:
    payload = _summary_with_counts()
    payload[field] = "0"
    with pytest.raises(ValueError, match=field):
        validate_collection_summary_payload(payload)


def test_validator_accepts_producer_counts(tmp_path: Path) -> None:
    payload = _summary_with_counts()
    validate_collection_summary_payload(payload)
    data = tmp_path / "data"
    data.mkdir()
    summary_path = data / "collection_summary.json"
    summary_path.write_text(json.dumps(payload), encoding="utf-8")
    assert (
        run_validate_collection_summary(argparse.Namespace(summary_path=summary_path))
        == 0
    )
    counts = _build_core_counts(data, tmp_path / "docs", tmp_path / "report")
    assert counts["collection_summary_available"] is True


@pytest.mark.parametrize("claim_owner", ["source_provenance", "source_traceability"])
def test_legacy_mirrored_normalized_digest_needs_hash_authority(
    tmp_path: Path, claim_owner: str
) -> None:
    payload = _summary_with_counts()
    payload.update(
        collected_sources=["aadr"],
        source_output_roots={"aadr": "data/aadr"},
        source_metadata={"aadr": {"version": "v62.0"}},
        source_hashes={"aadr": {"snapshot_sha256": "a" * 64}},
        source_provenance={"aadr": {"version": "v62.0"}},
        source_replacement_rules={"aadr": {"refresh_mode": "staging_swap"}},
        source_traceability={"aadr": {"source_version": "v62.0"}},
    )
    # The previously supported sparse legacy receipt still has no normalized claim.
    validate_collection_summary_payload(payload)
    owner = payload[claim_owner]
    assert isinstance(owner, dict)
    owner["aadr"]["normalized_sha256"] = "b" * 64
    path = tmp_path / "summary.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="missing hash authority.*normalized_sha256"):
        validate_collection_summary_file(path)
    hashes = payload["source_hashes"]
    assert isinstance(hashes, dict)
    hashes["aadr"]["normalized_sha256"] = "b" * 64
    validate_collection_summary_payload(payload)
    hashes["aadr"]["normalized_sha256"] = "c" * 64
    with pytest.raises(ValueError, match="normalized_sha256 disagrees"):
        validate_collection_summary_payload(payload)


@pytest.mark.parametrize(
    ("owner", "field", "value"),
    [
        ("source_metadata", "version", "v63"),
        ("source_provenance", "version", "v63"),
        ("source_traceability", "source_version", "v63"),
        ("source_traceability", "source_version", None),
        ("source_provenance", "version", " "),
    ],
)
def test_legacy_declared_versions_cannot_disagree(
    tmp_path: Path, owner: str, field: str, value: object
) -> None:
    payload = _summary_with_counts()
    payload.update(
        collected_sources=["aadr"],
        source_output_roots={"aadr": "data/aadr"},
        source_metadata={"aadr": {"version": "v62"}},
        source_hashes={"aadr": {"snapshot_sha256": "a" * 64}},
        source_provenance={"aadr": {"version": "v62"}},
        source_replacement_rules={"aadr": {"refresh_mode": "staging_swap"}},
        source_traceability={"aadr": {"source_version": "v62"}},
    )
    validate_collection_summary_payload(payload)
    row = payload[owner]
    assert isinstance(row, dict)
    row["aadr"][field] = value
    path = tmp_path / "collection_summary.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="legacy source versions disagree"):
        validate_collection_summary_file(path)
    del row["aadr"][field]
    validate_collection_summary_payload(payload)


@pytest.mark.parametrize(
    ("owner", "field", "expected", "conflicting"),
    [
        ("source_provenance", "snapshot_root", "data/aadr", "data/sead"),
        (
            "source_provenance",
            "normalized_root",
            "data/aadr/normalized",
            "data/sead/normalized",
        ),
        ("source_replacement_rules", "final_output_root", "data/aadr", "data/sead"),
        ("source_traceability", "source_identity", "aadr", "sead"),
    ],
)
def test_legacy_explicit_identity_claims_must_agree(
    tmp_path: Path, owner: str, field: str, expected: str, conflicting: str
) -> None:
    payload = _summary_with_counts()
    payload.update(
        collected_sources=["aadr"],
        source_output_roots={"aadr": "data/aadr"},
        source_metadata={"aadr": {"version": "v62"}},
        source_hashes={"aadr": {"snapshot_sha256": "a" * 64}},
        source_provenance={"aadr": {"version": "v62"}},
        source_replacement_rules={"aadr": {}},
        source_traceability={"aadr": {"source_version": "v62"}},
    )
    row = payload[owner]
    assert isinstance(row, dict)
    row["aadr"][field] = expected
    validate_collection_summary_payload(payload)
    row["aadr"][field] = conflicting
    path = tmp_path / "collection_summary.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="legacy source identity or paths disagree"):
        validate_collection_summary_file(path)
    del row["aadr"][field]
    validate_collection_summary_payload(payload)


class CollectionSummarySchemaUnitTests(unittest.TestCase):
    def test_validate_collection_summary_payload_accepts_complete_payload(self) -> None:
        payload: dict[str, object] = {
            **initialize_source_counts(),
            "generated_on": "2026-05-01",
            "output_root": "data",
            "version": "v62.0",
            "collected_sources": ["aadr"],
            "source_output_roots": {
                "aadr": "data/aadr",
                "aadr_version_dir": "data/aadr/v62.0",
            },
            "source_metadata": {"aadr": {"version": "v62.0"}},
            "source_hashes": {"aadr": {"snapshot_sha256": "a" * 64}},
            "source_provenance": {"aadr": {"version": "v62.0"}},
            "source_replacement_rules": {"aadr": {"refresh_mode": "staging_swap"}},
            "source_traceability": {"aadr": {"source_version": "v62.0"}},
            "contract_artifacts": {
                "source_family_contracts": "data/source_family_contracts.json",
                "source_family_evidence_stage_matrix": "data/source_family_evidence_stage_matrix.json",
                "source_spatiotemporal_posture_registry": "data/source_spatiotemporal_posture_registry.json",
                "source_fact_ownership_registry": "data/source_fact_ownership_registry.json",
                "evidence_artifact_contracts": "data/evidence_artifact_contracts.json",
            },
            "source_family_state_rows": [
                {
                    "source_key": "aadr",
                    "raw_status": "present",
                    "normalized_status": "present",
                    "reviewed_status": "present",
                    "published_status": "present",
                    "authority_status": "not_required",
                    "authority_reasons": [],
                    "coverage_metrics": {"aadr_file_count": 2},
                }
            ],
            "summary_path": "data/collection_summary.json",
        }

        validate_collection_summary_payload(payload)
        rows = payload["source_family_state_rows"]
        self.assertIsInstance(rows, list)
        assert isinstance(rows, list)
        row = rows[0]
        self.assertIsInstance(row, dict)
        assert isinstance(row, dict)
        row.pop("authority_status")
        with self.assertRaisesRegex(ValueError, "missing field: authority_status"):
            validate_collection_summary_payload(payload)

    def test_validate_collection_summary_payload_rejects_missing_source_hashes(
        self,
    ) -> None:
        payload: dict[str, object] = {
            **initialize_source_counts(),
            "generated_on": "2026-05-01",
            "output_root": "data",
            "version": "v62.0",
            "collected_sources": ["aadr"],
            "source_output_roots": {"aadr": "data/aadr"},
            "source_metadata": {"aadr": {"version": "v62.0"}},
            "source_hashes": {},
            "source_provenance": {"aadr": {"version": "v62.0"}},
            "source_replacement_rules": {"aadr": {"refresh_mode": "staging_swap"}},
            "source_traceability": {"aadr": {"source_version": "v62.0"}},
            "contract_artifacts": {
                "source_family_contracts": "data/source_family_contracts.json",
                "source_family_evidence_stage_matrix": "data/source_family_evidence_stage_matrix.json",
                "source_spatiotemporal_posture_registry": "data/source_spatiotemporal_posture_registry.json",
                "source_fact_ownership_registry": "data/source_fact_ownership_registry.json",
                "evidence_artifact_contracts": "data/evidence_artifact_contracts.json",
            },
            "source_family_state_rows": [
                {
                    "source_key": "aadr",
                    "raw_status": "present",
                    "normalized_status": "present",
                    "reviewed_status": "present",
                    "published_status": "present",
                    "authority_status": "not_required",
                    "authority_reasons": [],
                    "coverage_metrics": {"aadr_file_count": 0},
                }
            ],
            "summary_path": "data/collection_summary.json",
        }

        with self.assertRaisesRegex(
            ValueError, "collection summary missing hashes for source: aadr"
        ):
            validate_collection_summary_payload(payload)

    def test_validate_collection_summary_file_reads_json_payload(self) -> None:
        payload: dict[str, object] = {
            **initialize_source_counts(),
            "generated_on": "2026-05-01",
            "output_root": "data",
            "version": "v62.0",
            "collected_sources": ["aadr"],
            "source_output_roots": {"aadr": "data/aadr"},
            "source_metadata": {"aadr": {"version": "v62.0"}},
            "source_hashes": {"aadr": {"snapshot_sha256": "a" * 64}},
            "source_provenance": {"aadr": {"version": "v62.0"}},
            "source_replacement_rules": {"aadr": {"refresh_mode": "staging_swap"}},
            "source_traceability": {"aadr": {"source_version": "v62.0"}},
            "contract_artifacts": {
                "source_family_contracts": "data/source_family_contracts.json",
                "source_family_evidence_stage_matrix": "data/source_family_evidence_stage_matrix.json",
                "source_spatiotemporal_posture_registry": "data/source_spatiotemporal_posture_registry.json",
                "source_fact_ownership_registry": "data/source_fact_ownership_registry.json",
                "evidence_artifact_contracts": "data/evidence_artifact_contracts.json",
            },
            "source_family_state_rows": [
                {
                    "source_key": "aadr",
                    "raw_status": "present",
                    "normalized_status": "present",
                    "reviewed_status": "present",
                    "published_status": "present",
                    "authority_status": "not_required",
                    "authority_reasons": [],
                    "coverage_metrics": {"aadr_file_count": 2},
                }
            ],
            "summary_path": "data/collection_summary.json",
        }

        with tempfile.TemporaryDirectory() as tmp:
            summary_path = Path(tmp) / "collection_summary.json"
            summary_path.write_text(json.dumps(payload), encoding="utf-8")
            loaded = validate_collection_summary_file(summary_path)

        self.assertEqual(loaded["version"], "v62.0")


if __name__ == "__main__":
    unittest.main()


@pytest.mark.parametrize(
    "mutation", ["duplicate", "blank_owner", "unknown_stage", "blank_metric"]
)
def test_source_family_rows_require_unambiguous_owners_and_stage_values(
    mutation: str,
) -> None:
    payload = _summary_with_counts()
    row = {
        "source_key": "aadr",
        "raw_status": "present",
        "normalized_status": "missing",
        "reviewed_status": "optional_absent",
        "published_status": "refused",
        "authority_status": "review_required",
        "authority_reasons": ["source_review"],
        "coverage_metrics": {"sample_count": 0},
    }
    payload["source_family_state_rows"] = [row]
    validate_collection_summary_payload(payload)
    if mutation == "duplicate":
        payload["source_family_state_rows"] = [row, dict(row)]
    elif mutation == "blank_owner":
        row["source_key"] = " "
    elif mutation == "unknown_stage":
        row["raw_status"] = "invented"
    else:
        row["coverage_metrics"] = {"": 0}
    with pytest.raises(ValueError):
        validate_collection_summary_payload(payload)


@pytest.mark.parametrize(
    "payload",
    [
        '{"generated_on":"first","generated_on":"second"}',
        '{"source_hashes":{"owner":{"snapshot_sha256":"a","snapshot_sha256":"b"}}}',
        '{"source_provenance":{"owner":{"source":"a","source":"b"}}}',
    ],
)
def test_file_refuses_duplicate_source_members(tmp_path: Path, payload: str) -> None:
    path = tmp_path / "collection_summary.json"
    path.write_text(payload, encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate JSON member"):
        validate_collection_summary_file(path)
