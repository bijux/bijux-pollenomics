"""Synthetic replay cases keep Laihalampi's claimed sample-age closure."""

from __future__ import annotations

from copy import deepcopy
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
REPLAY = ROOT / "reports/science/laihalampi-lra-input/replay.py"


@pytest.fixture
def replay() -> Any:
    spec = importlib.util.spec_from_file_location("laihalampi_replay", REPLAY)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def source(
    tmp_path: Path, replay: Any, monkeypatch: pytest.MonkeyPatch
) -> dict[str, Any]:
    raw = tmp_path / "data/landclim/raw"
    raw.mkdir(parents=True)
    for filename, key in (
        ("landclim_i_land_cover_types.xlsx", "LANDCLIM_I_SHA256"),
        ("landclim_ii_site_metadata.xlsx", "LANDCLIM_II_SHA256"),
    ):
        body = filename.encode()
        (raw / filename).write_bytes(body)
        monkeypatch.setattr(replay, key, hashlib.sha256(body).hexdigest())
    (raw / "landclim_sources.json").write_bytes(b"successor")
    predecessor = tmp_path / "data/landclim/provenance/landclim-raw-predecessor.json"
    predecessor.parent.mkdir(parents=True)
    predecessor.write_bytes(b"predecessor")
    monkeypatch.setattr(
        replay,
        "read_xlsx_sheet_rows",
        lambda *_: [
            ["", "", "", "", "", "", "Area of site (ha) (*Actual size)"],
            ["FIN", "Laihalampi", "", "", "", "", "25.50*"],
        ],
    )
    metadata = {
        "SiteName": "Laihalampi",
        "Country": "Finland",
        "csvfilename": "LAIH",
        "siteType": "lake",
        "nPollenSamples": "150",
        "nTWs": "24",
        "siteradius": "285",
        "chronologySource": "Authors chronology",
        "DataRestricted/NotRestriced": "R",
        "londd": "25",
        "latdd": "60",
    }
    calls: list[Path | None] = []

    def inventory(_: Path, *, predecessor_receipt: Path | None = None) -> Any:
        calls.append(predecessor_receipt)
        return SimpleNamespace(
            records=[
                SimpleNamespace(
                    values=[
                        SimpleNamespace(column=k, raw=v) for k, v in metadata.items()
                    ]
                )
            ]
        )

    monkeypatch.setattr(replay, "read_landclim_study_inventory", inventory)
    monkeypatch.setattr(replay, "require_landclim_site_radius_metres", lambda *_: None)
    cohort = tmp_path / "docs/report/regions/nordic/direct-pollen/cohort.csv"
    cohort.parent.mkdir(parents=True)
    with cohort.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["site_id", "country", "candidate_samples", "dataset_ids"]
        )
        writer.writeheader()
        writer.writerow(
            {
                "site_id": replay.SITE,
                "country": "FI",
                "candidate_samples": "150",
                "dataset_ids": replay.DATASET,
            }
        )
    monkeypatch.setattr(
        replay, "COHORT_SHA256", hashlib.sha256(cohort.read_bytes()).hexdigest()
    )
    snapshot, build = "synthetic-snapshot", "synthetic-build"
    samples = [
        {
            "sample_id": f"neotoma:sample:{i}",
            "source_sample_id": i,
            "source_payload": {"sampleid": i},
            "site_id": replay.SITE,
            "dataset_id": replay.DATASET,
            "collection_unit_id": replay.CORE,
            "source_snapshot_id": snapshot,
            "build_id": build,
            "source_depth": i,
        }
        for i in range(1, 151)
    ]
    ages = [
        {
            "subject_id": row["sample_id"],
            "source_record_id": row["sample_id"],
            "subject_type": "sample",
            "source_family": "neotoma",
            "site_id": replay.SITE,
            "dataset_id": replay.DATASET,
            "collection_unit_id": replay.CORE,
            "source_snapshot_id": snapshot,
            "provenance_record_id": snapshot,
            "build_id": build,
            "chronology_id": chronology,
            "source_payload": {
                "chronologyid": native,
                "agetype": "Calibrated radiocarbon years BP"
                if chronology == replay.CALIBRATED
                else "Radiocarbon years BP",
                "age": row["source_depth"],
                "ageyounger": None,
                "ageolder": None,
            },
            "comparability_status": status,
        }
        for row in samples
        for chronology, native, status in (
            (replay.CALIBRATED, 37160, "comparable"),
            (replay.RADIOCARBON, 37159, "context_only"),
        )
    ]
    for age in ages:
        payload = age["source_payload"]
        age.update(
            source_age_type=payload["agetype"],
            source_age_value=payload["age"],
            source_age_younger=payload["ageyounger"],
            source_age_older=payload["ageolder"],
        )
        posture = replay.age_temporal_posture(payload)
        for key in (
            "calibration_status",
            "comparability_status",
            "younger_bp",
            "older_bp",
        ):
            age[key] = posture[key]
        age["admission_reason"] = posture["reason_code"]
        age["refusal_reason"] = None
        claim_digest = replay.neotoma_digest(
            {
                "sample_id": age["subject_id"],
                "dataset_id": replay.DATASET,
                "source_payload": age["source_payload"],
            }
        )[:24]
        age["chronology_claim_id"] = f"neotoma:age-claim:{claim_digest}:1"
        age["source_relation_path"] = (
            f"{replay.DATASET}/{age['subject_id']}/ages/{claim_digest}:1"
        )
    controls = [
        {
            "chronology_id": replay.CALIBRATED,
            "source_payload": {"depth": i, "geochron": {"labnumber": lab}},
        }
        for i, lab in enumerate(
            ["Hela-4417", "Hela-4418", "Hela-4419", "Hela-4420", "Hela-4459", ""]
        )
    ]
    surfaces = {
        "sites": [
            {
                "site_id": replay.SITE,
                "source_snapshot_id": snapshot,
                "build_id": build,
                "source_payload": {"geography": json.dumps({"coordinates": [25, 60]})},
            }
        ],
        "datasets": [
            {
                "dataset_id": replay.DATASET,
                "collection_unit_id": replay.CORE,
                "site_id": replay.SITE,
                "source_snapshot_id": snapshot,
                "build_id": build,
            }
        ],
        "collection_units": [
            {
                "collection_unit_id": replay.CORE,
                "site_id": replay.SITE,
                "source_snapshot_id": snapshot,
                "build_id": build,
                "source_payload": {"handle": "LAIH"},
            }
        ],
        "chronologies": [
            {
                "chronology_id": replay.CALIBRATED,
                "site_id": replay.SITE,
                "collection_unit_id": replay.CORE,
                "source_chronology_id": 37160,
                "source_snapshot_id": snapshot,
                "build_id": build,
                "source_payload": {
                    "chronology": {"agemodel": "non-parametric weighted regression"}
                },
            },
            {
                "chronology_id": replay.RADIOCARBON,
                "site_id": replay.SITE,
                "collection_unit_id": replay.CORE,
                "source_chronology_id": 37159,
                "source_snapshot_id": snapshot,
                "build_id": build,
            },
        ],
        "samples": samples,
        "age_claims": ages,
        "chronology_controls": controls,
    }
    return {
        "repository": tmp_path,
        "relational": tmp_path / "data/neotoma/relational",
        "surfaces": surfaces,
        "calls": calls,
        "predecessor": predecessor,
    }


def write_surfaces(source: dict[str, Any]) -> None:
    root = source["relational"]
    root.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {"surfaces": {}}
    for name, rows in source["surfaces"].items():
        path = root / (name + ".json")
        body = json.dumps({"rows": rows}).encode()
        path.write_bytes(body)
        manifest["surfaces"][name] = {
            "parts": [
                {
                    "path": path.name,
                    "sha256": hashlib.sha256(body).hexdigest(),
                    "row_count": len(rows),
                }
            ]
        }
    (root / "manifest.json").write_text(json.dumps(manifest))


def test_successor_replay_binds_predecessor_and_closes_each_sample(
    source: dict[str, Any], replay: Any
) -> None:
    write_surfaces(source)
    result = replay.produce(source["repository"])
    assert source["calls"] == [source["predecessor"]]
    assert result["neotoma_source_samples"] == 150
    assert result["neotoma_comparable_calibrated_sample_ages"] == 150
    assert result["lra_admitted_samples"] == 0


def test_duplicate_age_for_one_sample_cannot_replace_another(
    source: dict[str, Any], replay: Any
) -> None:
    ages = source["surfaces"]["age_claims"]
    ages[2] = deepcopy(ages[0])
    write_surfaces(source)
    with pytest.raises(ValueError, match="chronology"):
        replay.produce(source["repository"])


def test_absent_predecessor_uses_legacy_reader(
    source: dict[str, Any], replay: Any
) -> None:
    source["predecessor"].unlink()
    write_surfaces(source)
    assert replay.produce(source["repository"])["lra_admitted_samples"] == 0
    assert source["calls"] == [None]


def test_identical_receipts_use_legacy_reader(
    source: dict[str, Any], replay: Any
) -> None:
    source["predecessor"].write_bytes(b"successor")
    write_surfaces(source)
    assert replay.produce(source["repository"])["lra_admitted_samples"] == 0
    assert source["calls"] == [None]


def test_duplicate_sample_identity_at_distinct_depth_refuses(
    source: dict[str, Any], replay: Any
) -> None:
    samples = source["surfaces"]["samples"]
    samples[1]["sample_id"] = samples[0]["sample_id"]
    samples[1]["source_sample_id"] = samples[0]["source_sample_id"]
    samples[1]["source_payload"] = deepcopy(samples[0]["source_payload"])
    write_surfaces(source)
    with pytest.raises(ValueError, match="sample identity"):
        replay.produce(source["repository"])


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("site_id", "other"),
        ("dataset_id", "other"),
        ("collection_unit_id", "other"),
        ("subject_type", "other"),
        ("source_family", "other"),
        ("source_record_id", "other"),
        ("source_snapshot_id", "other"),
        ("provenance_record_id", "other"),
        ("build_id", "other"),
    ],
)
def test_age_claim_owner_and_source_identity_refuse_mismatch(
    source: dict[str, Any], replay: Any, field: str, bad: str
) -> None:
    source["surfaces"]["age_claims"][0][field] = bad
    write_surfaces(source)
    with pytest.raises(ValueError, match="chronology"):
        replay.produce(source["repository"])


def test_age_claim_raw_chronology_id_cannot_disagree(
    source: dict[str, Any], replay: Any
) -> None:
    source["surfaces"]["age_claims"][0]["source_payload"]["chronologyid"] = 37159
    write_surfaces(source)
    with pytest.raises(ValueError, match="chronology"):
        replay.produce(source["repository"])


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("site_id", "other"),
        ("collection_unit_id", "other"),
        ("source_snapshot_id", ""),
        ("build_id", ""),
        ("source_sample_id", True),
    ],
)
def test_sample_owner_and_native_identity_refuse_mismatch(
    source: dict[str, Any], replay: Any, field: str, bad: object
) -> None:
    source["surfaces"]["samples"][0][field] = bad
    write_surfaces(source)
    with pytest.raises(ValueError, match="sample"):
        replay.produce(source["repository"])


@pytest.mark.parametrize(
    "surface", ["sites", "datasets", "collection_units", "chronologies"]
)
def test_source_snapshot_mismatch_refuses(
    source: dict[str, Any], replay: Any, surface: str
) -> None:
    source["surfaces"][surface][0]["source_snapshot_id"] = "other"
    write_surfaces(source)
    with pytest.raises(ValueError, match="snapshot|chronology"):
        replay.produce(source["repository"])


@pytest.mark.parametrize(
    "field", ["chronology_claim_id", "source_relation_path", "source_payload"]
)
def test_normalized_age_identity_cannot_disagree_with_source_payload(
    source: dict[str, Any], replay: Any, field: str
) -> None:
    age = source["surfaces"]["age_claims"][0]
    if field == "source_payload":
        age[field]["age"] = 123
    else:
        age[field] = "other"
    write_surfaces(source)
    with pytest.raises(ValueError, match="chronology"):
        replay.produce(source["repository"])


@pytest.mark.parametrize(
    "case", ["invalid_calibrated_type", "missing_radiocarbon_point"]
)
def test_coherent_age_digest_cannot_mask_invalid_raw_posture(
    source: dict[str, Any], replay: Any, case: str
) -> None:
    age = source["surfaces"]["age_claims"][
        0 if case == "invalid_calibrated_type" else 1
    ]
    payload = age["source_payload"]
    if case == "invalid_calibrated_type":
        payload["agetype"] = "unknown"
        age["source_age_type"] = "unknown"
    else:
        payload["age"] = None
        age["source_age_value"] = None
    claim_digest = replay.neotoma_digest(
        {
            "sample_id": age["subject_id"],
            "dataset_id": replay.DATASET,
            "source_payload": payload,
        }
    )[:24]
    age["chronology_claim_id"] = f"neotoma:age-claim:{claim_digest}:1"
    age["source_relation_path"] = (
        f"{replay.DATASET}/{age['subject_id']}/ages/{claim_digest}:1"
    )
    write_surfaces(source)
    with pytest.raises(ValueError, match="chronology"):
        replay.produce(source["repository"])
