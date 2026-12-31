"""Exercise the current Nordic source reader's chronology selection boundary."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.materialization import api
from bijux_pollenomics_dev.source_completion import nordic_direct_pollen as study


def source_frame(root: Path, case: str, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Construct a hash-bound synthetic frame with a stubbed prior screen."""
    root.mkdir()
    claim: dict[str, Any] = {
        "chronology_claim_id": "claim:owned",
        "chronology_id": "model:one",
        "subject_type": "sample",
        "subject_id": "sample:one",
        "comparability_status": "comparable",
        "source_age_type": "Calendar years BP",
        "source_age_value": 200,
        "source_payload": {"age": 200, "agetype": "Calendar years BP"},
        "younger_bp": 200,
        "older_bp": 200,
    }
    model = {
        "chronology_id": "model:one",
        "source_is_default_assertion": True,
        "source_payload": {"chronology": {"isdefault": True}},
    }
    ages = [claim]
    conflicts: list[dict[str, Any]] = []
    if case == "foreign":
        ages.append(
            {
                **claim,
                "chronology_claim_id": "claim:foreign",
                "chronology_id": "model:foreign",
            }
        )
    elif case == "malformed":
        model["source_is_default_assertion"] = False
        model["source_payload"] = {"chronology": {"isdefault": "false"}}
    elif case == "conflict":
        conflicts.append(
            {"conflict_kind": "chronology_payload_conflict", "subject_id": "model:one"}
        )
    elif case == "unidentified":
        ages.append(
            {key: value for key, value in claim.items() if key != "chronology_claim_id"}
        )
    surfaces: dict[str, list[dict[str, Any]]] = {
        "samples": [
            {
                "sample_id": "sample:one",
                "dataset_id": "dataset:one",
                "site_id": "site:one",
                "country_code": "DK",
            }
        ],
        "datasets": [
            {
                "dataset_id": "dataset:one",
                "country_code": "DK",
                "source_payload": {"database": "European Pollen Database"},
            }
        ],
        "sites": [
            {
                "site_id": "site:one",
                "country_code": "DK",
                "source_payload": {
                    "sitename": "Example",
                    "geography": {"type": "Point", "coordinates": [10, 55]},
                },
            }
        ],
        "age_claims": ages,
        "chronologies": [model],
        "conflicts": conflicts,
        "observations": [],
    }
    manifest: dict[str, Any] = {
        "source_snapshot_id": study.SOURCE_SNAPSHOT,
        "build_id": study.RELATIONAL_BUILD,
        "surfaces": {},
    }
    for name, rows in surfaces.items():
        document = {
            "source_snapshot_id": study.SOURCE_SNAPSHOT,
            "build_id": study.RELATIONAL_BUILD,
            "rows": rows,
        }
        raw = json.dumps(document).encode()
        (root / f"{name}.json").write_bytes(raw)
        manifest["surfaces"][name] = {
            "row_count": len(rows),
            "parts": [
                {"path": f"{name}.json", "sha256": hashlib.sha256(raw).hexdigest()}
            ],
        }
    (root / "manifest.json").write_text(json.dumps(manifest))
    screen = {
        "candidate_sample_ids": ["sample:one"],
        "sample_decisions": [
            {
                "sample_id": "sample:one",
                "owned_comparable_age_claim_ids": ["claim:owned"],
            }
        ],
        "country_denominators": {"DK": {"screen_candidate_samples": 1}},
    }
    monkeypatch.setattr(study, "COUNTRIES", ("DK",))
    monkeypatch.setattr(
        api,
        "inspect_neotoma_lra_pollen_screen",
        lambda **_: SimpleNamespace(as_dict=lambda: screen),
    )
    return root


def test_current_reader_selects_screen_owned_age_and_reports_foreign_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = source_frame(tmp_path / "source", "foreign", monkeypatch)
    _, metadata, pins, _, _ = study._neotoma_candidates(root, tmp_path)
    assert metadata["DK"]["selected_age_claim_ids"] == {"sample:one": "claim:owned"}
    assert metadata["DK"]["nonowned_comparable_age_claims"] == [
        {"sample_id": "sample:one", "claim_ids": ["claim:foreign"]}
    ]
    assert "conflicts.json" in pins


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("malformed", "malformed_source_chronology_default"),
        ("conflict", "conflicting_source_chronology_model"),
        ("unidentified", "missing_or_duplicate_chronology_claim_identity"),
    ],
)
def test_current_reader_records_specific_source_age_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, reason: str
) -> None:
    root = source_frame(tmp_path / "source", case, monkeypatch)
    _, metadata, _, _, _ = study._neotoma_candidates(root, tmp_path)
    assert metadata["DK"]["candidate_samples"] == 0
    assert metadata["DK"]["excluded_age_claims"][0]["reason"] == reason
    if case == "unidentified":
        assert metadata["DK"]["excluded_age_claims"][0]["unidentified_claim_count"] == 1
