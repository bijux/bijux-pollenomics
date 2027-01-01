"""Keep modeled cover from becoming an independent pollen validation claim."""

from __future__ import annotations

import csv
import hashlib
import json
from math import degrees, pi
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.landclim.published_inventory import (
    read_landclim_published_inventory,
)
from bijux_pollenomics.core.geospatial.distance import EARTH_RADIUS_KM
from bijux_pollenomics_dev.source_completion.swedish_model_lineage import (
    COHORT,
    MODELED_WINDOWS,
    SITES,
    SYNTHESIS,
    _distance_km,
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
        *[item["path"] for item in retained["inputs"]],
        MODELED_WINDOWS.as_posix(),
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


def test_target_window_roster_matches_authenticated_published_archive() -> None:
    inventory = read_landclim_published_inventory(
        REPOSITORY / "data/landclim/raw",
        predecessor_receipt=REPOSITORY
        / "data/landclim/provenance/landclim-raw-predecessor.json",
    )
    assert (
        inventory.archive_sha256
        == "c585f0691ad95342b8aba083b90fe91dc398f985b6b7fbc19561299389c4fb86"
    )
    rows = _synthesis_rows(REPOSITORY / SYNTHESIS)
    by_target: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        by_target.setdefault(row["target_name"], []).append(row)
    assert len(by_target) == 6
    for target_rows in by_target.values():
        grids = {row["landclim_grid_record_id"] for row in target_rows}
        assert len(grids) == 1
        source = [record for record in inventory.records if record.cell_id in grids]
        assert len(source) == 25
        published_windows = {
            record.time_window.removesuffix(" BP") for record in source
        }
        projected_windows = {
            f"{row['time_start_bp']}-{row['time_end_bp']}" for row in target_rows
        }
        assert len(target_rows) == len(published_windows) == 25
        assert projected_windows == published_windows


def test_changed_site_sample_count_refuses_identity(tmp_path: Path) -> None:
    for source in (SITES, SYNTHESIS, MODELED_WINDOWS):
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
    for source in (COHORT, SITES, SYNTHESIS, MODELED_WINDOWS):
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


def test_reassigning_a_target_grid_is_refused(tmp_path: Path) -> None:
    _stage_lineage_inputs(tmp_path)
    destination = tmp_path / SYNTHESIS
    rows = _synthesis_rows(destination)
    for row in rows:
        if row["target_name"] == "Finjasjön":
            row["landclim_grid_record_id"] = "1180"
            row["landclim_record_id"] = row["landclim_record_id"].replace(
                ":829:", ":1180:"
            )
    _replace_csv(destination, rows)
    with pytest.raises(ValueError, match="target/window differs from LandClim"):
        publish(tmp_path, tmp_path / "output")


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
    rows.reverse()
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
    assert target_result["shared_input_site_records"] == []
    receipt = next(item for item in report["inputs"] if item["path"] == str(SYNTHESIS))
    assert receipt["sha256"] == hashlib.sha256(captured).hexdigest()
    assert receipt["sha256"] != hashlib.sha256(original).hexdigest()
    assert calls == 1


def _synthesis_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def _replace_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.unlink()
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_coupled_record_changes_cannot_override_grid_and_window_identity(
    tmp_path: Path,
) -> None:
    _stage_lineage_inputs(tmp_path)
    rows = _synthesis_rows(tmp_path / SYNTHESIS)
    original = rows[0]["landclim_record_id"]
    foreign = "937075:999:0-100-bp"
    for row in rows:
        if row["landclim_record_id"] == original:
            row["landclim_record_id"] = foreign
    _replace_csv(tmp_path / SYNTHESIS, rows)
    path = tmp_path / MODELED_WINDOWS
    data = json.loads(path.read_bytes())
    feature = next(
        f for f in data["features"] if f["properties"]["record_id"] == original
    )
    feature["properties"]["record_id"] = foreign
    path.unlink()
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="window.*identity"):
        publish(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_coupled_window_omission_is_not_a_complete_roster(tmp_path: Path) -> None:
    _stage_lineage_inputs(tmp_path)
    rows = _synthesis_rows(tmp_path / SYNTHESIS)
    removed = rows[0]["landclim_record_id"]
    _replace_csv(
        tmp_path / SYNTHESIS, [r for r in rows if r["landclim_record_id"] != removed]
    )
    path = tmp_path / MODELED_WINDOWS
    data = json.loads(path.read_bytes())
    data["features"] = [
        f for f in data["features"] if f["properties"]["record_id"] != removed
    ]
    path.unlink()
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="source window roster"):
        publish(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


@pytest.mark.parametrize(
    "changed", ["repeat", "foreign", "coordinates", "coordinates-reversed", "omission"]
)
def test_synthesis_refuses_changed_target_and_window_support(
    tmp_path: Path, changed: str
) -> None:
    _stage_lineage_inputs(tmp_path)
    path = tmp_path / SYNTHESIS
    rows = _synthesis_rows(path)
    if changed == "repeat":
        rows[1] = dict(rows[0])
    elif changed == "foreign":
        rows[1]["landclim_record_id"] = "937075:999:0-100-bp"
    elif changed.startswith("coordinates"):
        rows[1]["latitude"] = "0"
        if changed == "coordinates-reversed":
            rows.reverse()
    else:
        rows.pop()
    _replace_csv(path, rows)
    with pytest.raises(ValueError, match="Swedish synthesis"):
        publish(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


@pytest.mark.parametrize("coordinate", ["NaN", "Inf", "91", "swapped"])
def test_lineage_rejects_invalid_or_swapped_cohort_coordinates(
    tmp_path: Path, coordinate: str
) -> None:
    _stage_lineage_inputs(tmp_path)
    path = tmp_path / COHORT
    rows = _synthesis_rows(path)
    if coordinate == "swapped":
        rows[0]["latitude_wgs84"], rows[0]["longitude_wgs84"] = (
            rows[0]["longitude_wgs84"],
            rows[0]["latitude_wgs84"],
        )
    else:
        rows[0]["latitude_wgs84"] = coordinate
    _replace_csv(path, rows)
    with pytest.raises(ValueError, match="latitude coordinate|site metadata mismatch"):
        publish(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


@pytest.mark.parametrize(
    "label", ["Pollen samples", "Sequence file", "LCGRID_ID", "Access posture"]
)
@pytest.mark.parametrize("reverse", [False, True])
def test_ambiguous_popup_labels_are_refused_in_both_orders(
    tmp_path: Path, label: str, reverse: bool
) -> None:
    _stage_lineage_inputs(tmp_path)
    path = tmp_path / SITES
    data = json.loads(path.read_bytes())
    feature = next(
        row
        for row in data["features"]
        if row["properties"]["record_id"] == "937075:BUS"
    )
    popup = feature["properties"]["popup_rows"]
    popup.append({"label": label, "value": "conflicting"})
    if reverse:
        popup.reverse()
    path.unlink()
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="requires exactly one"):
        publish(tmp_path, tmp_path / "output")


@pytest.mark.parametrize("value", [True, 69.5, "69.5"])
def test_popup_sample_count_is_validated_before_matching(
    tmp_path: Path, value: object
) -> None:
    _stage_lineage_inputs(tmp_path)
    path = tmp_path / SITES
    data = json.loads(path.read_bytes())
    feature = next(
        row
        for row in data["features"]
        if row["properties"]["record_id"] == "937075:BUS"
    )
    popup = next(
        row
        for row in feature["properties"]["popup_rows"]
        if row["label"] == "Pollen samples"
    )
    popup["value"] = value
    path.unlink()
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="unsigned integer"):
        publish(tmp_path, tmp_path / "output")


@pytest.mark.parametrize("offset_km", [0.000999, 0.001001])
def test_lineage_admits_only_the_unrounded_one_metre_tolerance(
    tmp_path: Path, offset_km: float
) -> None:
    _stage_lineage_inputs(tmp_path)
    cohort = next(
        row
        for row in _synthesis_rows(tmp_path / COHORT)
        if row["collection_unit"] == "BUS"
    )
    path = tmp_path / SITES
    data = json.loads(path.read_bytes())
    feature = next(
        row
        for row in data["features"]
        if row["properties"]["record_id"] == "937075:BUS"
    )
    feature["geometry"]["coordinates"] = [
        float(cohort["longitude_wgs84"]),
        float(cohort["latitude_wgs84"]) + degrees(offset_km / EARTH_RADIUS_KM),
    ]
    path.unlink()
    path.write_text(json.dumps(data))
    output = tmp_path / "output"
    if offset_km < 0.001:
        assert publish(tmp_path, output)["matched_site_count"] == 3
    else:
        with pytest.raises(ValueError, match="site metadata mismatch: 937075:BUS"):
            publish(tmp_path, output)
        assert not output.exists()


def test_spherical_distance_preserves_coincidence_and_antipodes() -> None:
    point = (-42.472, -72.0)
    antipode = (42.472, 108.0)
    near_antipode = (42.47199999, 108.0)
    assert _distance_km(*point, *point) == 0.0
    assert _distance_km(*point, *antipode) == pytest.approx(pi * EARTH_RADIUS_KM)
    near_distance = _distance_km(*point, *near_antipode)
    assert near_distance == pytest.approx(pi * EARTH_RADIUS_KM, abs=0.001)
    assert near_distance == _distance_km(*near_antipode, *point)
