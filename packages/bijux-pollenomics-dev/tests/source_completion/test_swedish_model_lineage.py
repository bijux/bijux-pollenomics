"""Keep modeled cover from becoming an independent pollen validation claim."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.swedish_model_lineage import (
    COHORT,
    SITES,
    SYNTHESIS,
    publish,
)

REPOSITORY = Path(__file__).resolve().parents[4]
GOVERNED = REPOSITORY / "docs/report/countries/sweden/pollen-model-lineage"


def test_published_grid_lineage_is_replayable(tmp_path: Path) -> None:
    report = publish(REPOSITORY, tmp_path)
    # The retained receipt names an older whole-site export. Compare the
    # consumed output fields and validate the current input bytes separately.
    retained = json.loads((GOVERNED / "report.json").read_text())
    assert {k: v for k, v in report.items() if k != "inputs"} == {
        k: v for k, v in retained.items() if k != "inputs"
    }
    assert [item["path"] for item in report["inputs"]] == [
        item["path"] for item in retained["inputs"]
    ]
    for item in report["inputs"]:
        assert (
            item["sha256"]
            == hashlib.sha256((REPOSITORY / item["path"]).read_bytes()).hexdigest()
        )
    assert report["matched_site_count"] == 3
    assert report["targets_sharing_bus_boke_grid"] == 5
    assert {
        row["target"]
        for row in report["targets"]
        if row["independent_model_validation"] == "unassessed"
    } == {"Finjasjön"}


def test_changed_site_sample_count_refuses_identity(tmp_path: Path) -> None:
    for source in (SITES, SYNTHESIS):
        destination = tmp_path / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.symlink_to(REPOSITORY / source)
    source_cohort = REPOSITORY / COHORT
    with source_cohort.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    rows[1]["sample_count"] = "70"
    destination = tmp_path / COHORT
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="metadata mismatch: 937075:BUS"):
        publish(tmp_path, tmp_path / "output")


def _stage_lineage_inputs(tmp_path: Path) -> None:
    for source in (COHORT, SITES, SYNTHESIS):
        destination = tmp_path / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.symlink_to(REPOSITORY / source)


def test_split_named_lakes_refuse_false_shared_grid(tmp_path: Path) -> None:
    _stage_lineage_inputs(tmp_path)
    destination = tmp_path / SITES
    data = json.loads(destination.read_text())
    feature = next(
        item
        for item in data["features"]
        if item["properties"]["record_id"] == "937075:BOKE"
    )
    next(
        item
        for item in feature["properties"]["popup_rows"]
        if item["label"] == "LCGRID_ID"
    )["value"] = 780
    destination.unlink()
    destination.write_text(json.dumps(data))
    with pytest.raises(
        ValueError, match="BUS/BOKE shared-grid lineage requires new review"
    ):
        publish(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_abb_only_target_does_not_count_as_bus_boke_overlap(tmp_path: Path) -> None:
    _stage_lineage_inputs(tmp_path)
    destination = tmp_path / SYNTHESIS
    with destination.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        if row["target_name"] == "Finjasjön":
            row["landclim_grid_record_id"] = "1180"
    destination.unlink()
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report = publish(tmp_path, tmp_path / "output")
    target = next(item for item in report["targets"] if item["target"] == "Finjasjön")
    assert target["shared_input_site_records"] == ["937075:ABB"]
    assert report["targets_sharing_bus_boke_grid"] == 5


def test_duplicate_landclim_owner_is_refused(tmp_path: Path) -> None:
    _stage_lineage_inputs(tmp_path)
    destination = tmp_path / SITES
    data = json.loads(destination.read_text())
    feature = next(
        item
        for item in data["features"]
        if item["properties"]["record_id"] == "937075:BUS"
    )
    data["features"].append(feature)
    destination.unlink()
    destination.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="site metadata repeats an owner"):
        publish(tmp_path, tmp_path / "output")


def test_cohort_site_identity_cannot_be_reassigned(tmp_path: Path) -> None:
    _stage_lineage_inputs(tmp_path)
    destination = tmp_path / COHORT
    with destination.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    next(row for row in rows if row["collection_unit"] == "BOKE")["neotoma_site_id"] = (
        "28869"
    )
    destination.unlink()
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="Swedish cohort identities changed"):
        publish(tmp_path, tmp_path / "output")


def test_lineage_receipt_hashes_the_synthesis_bytes_actually_consumed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import io

    _stage_lineage_inputs(tmp_path)
    target = tmp_path / SYNTHESIS
    original_read_bytes = Path.read_bytes
    original = original_read_bytes(target)
    rows = list(csv.DictReader(io.StringIO(original.decode("utf-8"), newline="")))
    for row in rows:
        if row["target_name"] == "Finjasjön":
            row["landclim_grid_record_id"] = "1180"
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    captured = buffer.getvalue().encode("utf-8")
    calls = 0

    def read_bytes(path: Path) -> bytes:
        nonlocal calls
        if path == target:
            calls += 1
            if calls == 1:
                return captured
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    report = publish(tmp_path, tmp_path / "output")
    target_result = next(
        item for item in report["targets"] if item["target"] == "Finjasjön"
    )
    assert target_result["shared_input_site_records"] == ["937075:ABB"]
    receipt = next(item for item in report["inputs"] if item["path"] == str(SYNTHESIS))
    assert receipt["sha256"] == hashlib.sha256(captured).hexdigest()
    assert receipt["sha256"] != hashlib.sha256(original).hexdigest()
    assert calls == 1
