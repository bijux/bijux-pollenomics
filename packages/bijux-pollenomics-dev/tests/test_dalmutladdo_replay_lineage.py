"""Synthetic replay controls enforce one-to-one source lineage."""

from copy import deepcopy
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
REPLAY = ROOT / "reports/science/dalmutladdo-lra-input/replay.py"


@pytest.fixture
def synthetic_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Any, Path]:
    spec = importlib.util.spec_from_file_location("dalmutladdo_replay", REPLAY)
    assert spec is not None and spec.loader is not None
    replay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(replay)
    original_verified = replay.verified
    monkeypatch.setattr(
        replay,
        "verified",
        lambda path, expected: (
            path
            if expected == replay.PAPER_SHA256
            else original_verified(path, expected)
        ),
    )
    controls_path = ROOT / "reports/science/dalmutladdo-lra-input/controls.csv"
    with controls_path.open(newline="", encoding="utf-8") as stream:
        controls = list(csv.DictReader(stream))
    lines = [
        "Dalmutladdo 69°10 A 355 7.2 11.5",
        "72 from Dalmutladdo",
        "at least 500 pollen grains",
    ]
    for row in controls:
        depth = float(row["depth_cm"])
        low = int(depth)
        lines.append(
            f"{low}–{low + 1} {row['lab']} {row['material']} {row['radiocarbon_bp']}\x03{row['radiocarbon_error']} {row['published_calibrated_bp']} {row['published_younger_bp']}–{row['published_older_bp']}"
        )
    monkeypatch.setattr(
        replay,
        "subprocess",
        SimpleNamespace(
            run=lambda *_args, **_kwargs: SimpleNamespace(
                stdout="\n".join(lines).encode()
            )
        ),
    )
    landclim = tmp_path / "data/landclim/raw"
    landclim.parent.mkdir(parents=True)
    shutil.copytree(ROOT / "data/landclim/raw", landclim)
    predecessor = tmp_path / "data/landclim/provenance/landclim-raw-predecessor.json"
    predecessor.parent.mkdir(parents=True)
    shutil.copyfile(
        ROOT / "data/landclim/provenance/landclim-raw-predecessor.json", predecessor
    )
    original_inventory = replay.read_landclim_study_inventory
    monkeypatch.setattr(
        replay,
        "read_landclim_study_inventory",
        lambda path, **_kwargs: original_inventory(
            path, predecessor_receipt=predecessor
        ),
    )
    cohort = "docs/report/regions/nordic/direct-pollen/cohort.csv"
    (tmp_path / cohort).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / cohort, tmp_path / cohort)
    source = ROOT / "data/neotoma/relational"
    dest = tmp_path / "data/neotoma/relational"
    shutil.copytree(source, dest)
    return replay, tmp_path


def _rewrite_surface(repo: Path, surface: str, mutate: Any) -> None:
    root = repo / "data/neotoma/relational"
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    part = manifest["surfaces"][surface]["parts"][0]
    file = root / part["path"]
    payload = json.loads(file.read_text())
    mutate(payload["rows"])
    data = json.dumps(payload, ensure_ascii=False).encode()
    file.write_bytes(data)
    part["sha256"] = hashlib.sha256(data).hexdigest()
    part["row_count"] = len(payload["rows"])
    manifest_path.write_text(json.dumps(manifest))


def test_replay_uses_retained_predecessor_receipt_for_current_assets(
    synthetic_replay: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.collection.sources.landclim.study_inventory import (
        read_landclim_study_inventory,
    )

    replay, root = synthetic_replay
    monkeypatch.setattr(
        replay, "read_landclim_study_inventory", read_landclim_study_inventory
    )
    controls, report = replay.produce(root, root / "synthetic-paper.pdf")
    assert len(controls) == 11
    assert report["neotoma_source_samples"] == 72


def test_replay_keeps_seven_asset_legacy_input_route(
    synthetic_replay: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.collection.sources.landclim.study_inventory import (
        read_landclim_study_inventory,
    )

    replay, root = synthetic_replay
    monkeypatch.setattr(
        replay, "read_landclim_study_inventory", read_landclim_study_inventory
    )
    old = root / "data/landclim/provenance/landclim-raw-predecessor.json"
    raw = root / "data/landclim/raw"
    shutil.copyfile(old, raw / "landclim_sources.json")
    (raw / "landclim_ii_contributors.xlsx").unlink()
    old.unlink()
    controls, report = replay.produce(root, root / "synthetic-paper.pdf")
    assert len(controls) == 11 and report["neotoma_source_samples"] == 72


@pytest.mark.parametrize("changed", ["predecessor", "successor", "other_asset"])
def test_replay_refuses_changed_landclim_custody_inputs(
    synthetic_replay: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch, changed: str
) -> None:
    from bijux_pollenomics.collection.sources.landclim.study_inventory import (
        read_landclim_study_inventory,
    )

    replay, root = synthetic_replay
    monkeypatch.setattr(
        replay, "read_landclim_study_inventory", read_landclim_study_inventory
    )
    paths = {
        "predecessor": root / "data/landclim/provenance/landclim-raw-predecessor.json",
        "successor": root / "data/landclim/raw/landclim_sources.json",
        "other_asset": root
        / "data/landclim/raw/landclim_i_plant_functional_types.xlsx",
    }
    with paths[changed].open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError):
        replay.produce(root, root / "synthetic-paper.pdf")


@pytest.mark.parametrize("chronology", ["AUTHOR_CHRONOLOGY", "EPD_CHRONOLOGY"])
def test_age_substitution_cannot_fake_one_claim_per_sample(
    synthetic_replay: tuple[Any, Path], chronology: str
) -> None:
    replay, root = synthetic_replay
    baseline, report = replay.produce(root, root / "synthetic-paper.pdf")
    assert len(baseline) == 11 and report["neotoma_author_calibrated_age_claims"] == 72

    def alter(rows: list[dict[str, Any]]) -> None:
        subset = [
            row
            for row in rows
            if row.get("chronology_id") == getattr(replay, chronology)
        ]
        assert len(subset) == 72
        subset[0]["subject_id"] = subset[1]["subject_id"]

    _rewrite_surface(root, "age_claims", alter)
    with pytest.raises(ValueError, match="age.claim"):
        replay.produce(root, root / "synthetic-paper.pdf")


@pytest.mark.parametrize("bad", [None, True, ""])
def test_non_identifier_sample_cannot_become_a_matched_subject(
    synthetic_replay: tuple[Any, Path], bad: object
) -> None:
    replay, root = synthetic_replay
    sample_part = root / "data/neotoma/relational/surfaces/samples/part-00001.json"
    sample_rows = json.loads(sample_part.read_text())["rows"]
    sample = next(
        row for row in sample_rows if row.get("dataset_id") == replay.DATASET_ID
    )
    original = sample["sample_id"]

    def alter_samples(rows: list[dict[str, Any]]) -> None:
        next(row for row in rows if row.get("sample_id") == original)["sample_id"] = bad

    def alter_ages(rows: list[dict[str, Any]]) -> None:
        for row in rows:
            if row.get("subject_id") == original:
                row["subject_id"] = bad

    _rewrite_surface(root, "samples", alter_samples)
    _rewrite_surface(root, "age_claims", alter_ages)
    with pytest.raises(ValueError, match="sample identit"):
        replay.produce(root, root / "synthetic-paper.pdf")


def test_swapped_subjects_cannot_hide_claim_owner_mismatch(
    synthetic_replay: tuple[Any, Path],
) -> None:
    replay, root = synthetic_replay

    def swap(rows: list[dict[str, Any]]) -> None:
        claims = [
            row for row in rows if row.get("chronology_id") == replay.AUTHOR_CHRONOLOGY
        ]
        claims[0]["subject_id"], claims[1]["subject_id"] = (
            claims[1]["subject_id"],
            claims[0]["subject_id"],
        )

    _rewrite_surface(root, "age_claims", swap)
    with pytest.raises(ValueError, match="age.claim"):
        replay.produce(root, root / "synthetic-paper.pdf")


@pytest.mark.parametrize(
    "field",
    [
        "site_id",
        "dataset_id",
        "collection_unit_id",
        "subject_type",
        "source_snapshot_id",
        "build_id",
    ],
)
def test_age_claim_must_keep_sample_source_relations(
    synthetic_replay: tuple[Any, Path], field: str
) -> None:
    replay, root = synthetic_replay

    def alter(rows: list[dict[str, Any]]) -> None:
        claim = next(
            row for row in rows if row.get("chronology_id") == replay.AUTHOR_CHRONOLOGY
        )
        claim[field] = "foreign"

    _rewrite_surface(root, "age_claims", alter)
    with pytest.raises(ValueError, match="age.claim"):
        replay.produce(root, root / "synthetic-paper.pdf")


def test_conflicting_duplicate_lab_cannot_disappear_in_lookup(
    synthetic_replay: tuple[Any, Path],
) -> None:
    replay, root = synthetic_replay

    def alter(rows: list[dict[str, Any]]) -> None:
        source = next(
            row
            for row in rows
            if row.get("chronology_id") == replay.AUTHOR_CHRONOLOGY
            and row["source_payload"]["geochron"]["labnumber"]
        )
        duplicate = deepcopy(source)
        duplicate["source_payload"]["geochron"]["geochronage"] += 1
        rows.insert(0, duplicate)

    _rewrite_surface(root, "chronology_controls", alter)
    with pytest.raises(ValueError, match="control|lab"):
        replay.produce(root, root / "synthetic-paper.pdf")
