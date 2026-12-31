"""Protect source separation and uncertainty in the Swedish lake comparison."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion import swedish_lake_trajectory
from bijux_pollenomics_dev.source_completion.swedish_lake_trajectory import (
    LINEAGE,
    PREPARED,
    SEAD,
    _pollen_status,
    _weighted_fractions,
    _weighted_transition,
    publish,
)

REPOSITORY = Path(__file__).resolve().parents[4]
GOVERNED = REPOSITORY / "docs/report/countries/sweden/observed-pollen-trajectory"


def _window_with_fraction(count: int, denominator: int) -> dict[str, Any]:
    fraction = count / denominator
    observation = {
        "sample_count": 1,
        "all_native_nisp": denominator,
        "closed_16_nisp": denominator,
        "taxa": {
            taxon: {
                "count": count,
                "native_fraction": fraction,
                "closed_16_fraction": fraction,
            }
            for taxon in ("Alnus", "Plantago lanceolata")
        },
    }
    observations = dict.fromkeys(("BUS", "BOKE"), observation)
    return {
        "observations": observations,
        "weighted_fractions": _weighted_fractions(observations),
    }


@pytest.mark.parametrize(
    "older_count,younger_count,denominator,expected",
    [(81, 82, 200, 1), (82, 81, 200, -1), (81, 82, 201, 0)],
)
def test_exact_threshold_direction_uses_count_ratios(
    older_count: int, younger_count: int, denominator: int, expected: int
) -> None:
    older = _window_with_fraction(older_count, denominator)
    younger = _window_with_fraction(younger_count, denominator)
    status = _pollen_status(
        older["observations"], younger["observations"], "Alnus", 0.005
    )
    assert status == (
        "descriptive_agreement"
        if expected
        else "cannot_conclude_denominator_or_effect_threshold"
    )
    comparison = _weighted_transition(older, younger, "Alnus", 0.005)
    for row in comparison.values():
        assert row["equal_site_direction"] == expected
        assert row["pooled_count_direction"] == expected


def test_exact_weighted_directions_keep_equal_site_and_pooled_denominators() -> None:
    old_bus = _window_with_fraction(40, 100)["observations"]["BUS"]
    new_bus = _window_with_fraction(41, 100)["observations"]["BUS"]
    boke = _window_with_fraction(120, 300)["observations"]["BOKE"]
    previous = {"BUS": old_bus, "BOKE": boke}
    current = {"BUS": new_bus, "BOKE": boke}
    older = {
        "observations": previous,
        "weighted_fractions": _weighted_fractions(previous),
    }
    younger = {
        "observations": current,
        "weighted_fractions": _weighted_fractions(current),
    }
    comparison = _weighted_transition(older, younger, "Alnus", 0.005)
    for row in comparison.values():
        assert row["equal_site_direction"] == 1
        assert row["pooled_count_direction"] == 0


def test_governed_trajectory_keeps_pollen_and_context_roles(tmp_path: Path) -> None:
    report = publish(REPOSITORY, tmp_path)
    assert (tmp_path / "report.json").read_bytes() == (
        GOVERNED / "report.json"
    ).read_bytes()
    assert (tmp_path / "transitions.csv").read_bytes() == (
        GOVERNED / "transitions.csv"
    ).read_bytes()
    assert report["bin_count"] == 13
    assert report["transition_count"] == 48
    assert report["country_scope"]["SE"].startswith("two named Swedish sites")
    assert all(
        report["country_scope"][country].startswith("not evaluated")
        for country in ("DK", "NO", "FI")
    )
    assert {row["pollen_site_direction_outcome"] for row in report["transitions"]} == {
        "descriptive_agreement",
        "descriptive_contradiction",
        "cannot_conclude_denominator_or_effect_threshold",
    }
    assert {row["land_use_outcome"] for row in report["windows"]} == {
        "cannot_conclude_no_independent_vegetation_measurement"
    }
    bus = report["windows"][2]["observations"]["BUS"]["sead_chronology_context"]
    assert bus["10km_neotoma_point"]["dated_feature_count"] == 129
    assert bus["10km_inventory_point"]["dated_feature_count"] == 115


def test_weighting_sensitivity_keeps_matched_count_estimands(tmp_path: Path) -> None:
    report = publish(REPOSITORY, tmp_path)
    sensitivity = report["weighting_sensitivity"]
    assert sensitivity["matched_transition_count"] == 48
    assert sensitivity["matched_denominator_comparison_count"] == 96
    assert sensitivity["by_denominator"] == {
        "all_native_nisp": {
            "matched_transition_count": 48,
            "direction_class_changed_count": 10,
            "opposite_qualified_direction_count": 4,
        },
        "closed_16_nisp": {
            "matched_transition_count": 48,
            "direction_class_changed_count": 9,
            "opposite_qualified_direction_count": 4,
        },
    }
    for window in report["windows"]:
        observations = window["observations"]
        weighted = window["weighted_fractions"]
        assert weighted["sample_count"] == sum(
            observations[site]["sample_count"] for site in ("BUS", "BOKE")
        )
        for denominator, fraction in (
            ("all_native_nisp", "native_fraction"),
            ("closed_16_nisp", "closed_16_fraction"),
        ):
            total = sum(observations[site][denominator] for site in ("BUS", "BOKE"))
            cell = weighted["denominators"][denominator]
            assert cell["pooled_denominator_count"] == total
            for taxon in report["taxa"]:
                assert cell["taxa"][taxon]["equal_site_fraction"] == pytest.approx(
                    sum(
                        observations[site]["taxa"][taxon][fraction]
                        for site in ("BUS", "BOKE")
                    )
                    / 2
                )
                assert cell["taxa"][taxon]["pooled_count_fraction"] == pytest.approx(
                    sum(
                        observations[site]["taxa"][taxon]["count"]
                        for site in ("BUS", "BOKE")
                    )
                    / total
                )
    reversal = next(
        row
        for row in report["transitions"]
        if row["older_bin_index"] == 8
        and row["younger_bin_index"] == 7
        and row["taxon"] == "Alnus"
        and row["minimum_change_fraction"] == 0.005
    )
    native = reversal["weighting_sensitivity"]["all_native_nisp"]
    assert native["equal_site_direction"] == -1
    assert native["pooled_count_direction"] == 1
    assert native["opposite_qualified_direction"] is True


def test_sample_age_bounds_change_requires_new_review(tmp_path: Path) -> None:
    for source in (SEAD, LINEAGE, PREPARED / "dataset-54001.json"):
        destination = tmp_path / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.symlink_to(REPOSITORY / source)
    source = REPOSITORY / PREPARED / "dataset-53995.json"
    data = json.loads(source.read_text())
    data["sample_age_bounds_present"] = True
    destination = tmp_path / PREPARED / "dataset-53995.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Sample-age uncertainty contract changed"):
        publish(tmp_path, tmp_path / "output")


def _staged_trajectory_inputs(tmp_path: Path) -> None:
    for source in (
        SEAD,
        LINEAGE,
        PREPARED / "dataset-53995.json",
        PREPARED / "dataset-54001.json",
    ):
        destination = tmp_path / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.symlink_to(REPOSITORY / source)


def test_duplicate_profile_cannot_impersonate_second_lake(tmp_path: Path) -> None:
    _staged_trajectory_inputs(tmp_path)
    destination = tmp_path / PREPARED / "dataset-53995.json"
    destination.unlink()
    destination.write_bytes((REPOSITORY / PREPARED / "dataset-54001.json").read_bytes())
    with pytest.raises(ValueError, match="Prepared lake identity differs"):
        publish(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


@pytest.mark.parametrize(
    "field",
    ["dataset_id", "site_id", "record_id", "group_id", "collection_unit", "site"],
)
def test_prepared_lake_fields_are_bound_to_named_cohort(
    tmp_path: Path, field: str
) -> None:
    _staged_trajectory_inputs(tmp_path)
    destination = tmp_path / PREPARED / "dataset-53995.json"
    data = json.loads(destination.read_text())
    data[field] = "wrong"
    destination.unlink()
    destination.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Prepared lake identity differs"):
        publish(tmp_path, tmp_path / "output")


def test_lineage_count_cannot_mask_missing_named_lake(tmp_path: Path) -> None:
    _staged_trajectory_inputs(tmp_path)
    destination = tmp_path / LINEAGE
    lineage = json.loads(destination.read_text())
    target = next(
        item
        for item in lineage["targets"]
        if "937075:BOKE" in item["shared_input_site_records"]
    )
    target["shared_input_site_records"].remove("937075:BOKE")
    destination.unlink()
    destination.write_text(json.dumps(lineage))
    with pytest.raises(ValueError, match="target/site grid identities differ"):
        publish(tmp_path, tmp_path / "output")


def test_lineage_split_grid_is_refused_even_when_reported_count_is_five(
    tmp_path: Path,
) -> None:
    _staged_trajectory_inputs(tmp_path)
    destination = tmp_path / LINEAGE
    lineage = json.loads(destination.read_text())
    next(
        site for site in lineage["sites"] if site["landclim_record_id"] == "937075:BOKE"
    )["landclim_grid_record_id"] = 780
    destination.unlink()
    destination.write_text(json.dumps(lineage))
    with pytest.raises(ValueError, match="target/site grid identities differ"):
        publish(tmp_path, tmp_path / "output")


def test_relabelled_duplicate_profile_is_not_a_distinct_lake(tmp_path: Path) -> None:
    _staged_trajectory_inputs(tmp_path)
    destination = tmp_path / PREPARED / "dataset-53995.json"
    original = json.loads(destination.read_text())
    duplicate = json.loads((tmp_path / PREPARED / "dataset-54001.json").read_text())
    for field in (
        "dataset_id",
        "site_id",
        "record_id",
        "group_id",
        "collection_unit",
        "site",
        "sample_count",
    ):
        duplicate[field] = original[field]
    destination.unlink()
    destination.write_text(json.dumps(duplicate))
    with pytest.raises(
        ValueError, match="Prepared lake source bytes require new review"
    ):
        publish(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_changed_lineage_bytes_require_review_even_when_grid_is_unchanged(
    tmp_path: Path,
) -> None:
    _staged_trajectory_inputs(tmp_path)
    destination = tmp_path / LINEAGE
    lineage = json.loads(destination.read_text())
    lineage["answer"] = "Altered claim"
    destination.unlink()
    destination.write_text(json.dumps(lineage))
    with pytest.raises(ValueError, match="lineage source bytes require new review"):
        publish(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_lineage_cannot_reassign_named_lake_to_another_site(tmp_path: Path) -> None:
    _staged_trajectory_inputs(tmp_path)
    destination = tmp_path / LINEAGE
    lineage = json.loads(destination.read_text())
    next(
        site for site in lineage["sites"] if site["landclim_record_id"] == "937075:BOKE"
    )["neotoma_site_id"] = 28869
    destination.unlink()
    destination.write_text(json.dumps(lineage))
    with pytest.raises(ValueError, match="wrong lake owner: BOKE"):
        publish(tmp_path, tmp_path / "output")


@pytest.mark.parametrize("source", [PREPARED / "dataset-53995.json", LINEAGE])
def test_consumed_source_bytes_must_match_pin_even_if_later_reads_are_original(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: Path
) -> None:
    _staged_trajectory_inputs(tmp_path)
    target = tmp_path / source
    original_read_bytes = Path.read_bytes
    original = original_read_bytes(target)
    changed = json.loads(original)
    if source == LINEAGE:
        changed["answer"] = "Changed claim"
    else:
        changed["bins"]["0"]["counts"]["Alnus"] += 1
    calls = 0

    def read_bytes(path: Path) -> bytes:
        nonlocal calls
        if path == target:
            calls += 1
            if calls == 1:
                return json.dumps(changed).encode()
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    with pytest.raises(ValueError, match="source bytes require new review"):
        publish(tmp_path, tmp_path / "output")
    assert calls == 1
    assert not (tmp_path / "output").exists()


def test_source_changed_during_comparison_is_not_published(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _staged_trajectory_inputs(tmp_path)
    target = tmp_path / PREPARED / "dataset-53995.json"
    original_read_bytes = Path.read_bytes
    calls = 0

    def read_bytes(path: Path) -> bytes:
        nonlocal calls
        raw = original_read_bytes(path)
        if path == target:
            calls += 1
            if calls > 1:
                return raw + b" "
        return raw

    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    with pytest.raises(ValueError, match="source bytes changed during comparison"):
        publish(tmp_path, tmp_path / "output")
    assert calls == 2
    assert not (tmp_path / "output").exists()


def test_missing_context_refuses_the_combined_report(tmp_path: Path) -> None:
    for source in (
        LINEAGE,
        PREPARED / "dataset-53995.json",
        PREPARED / "dataset-54001.json",
    ):
        destination = tmp_path / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.symlink_to(REPOSITORY / source)
    context = tmp_path / SEAD
    context.parent.mkdir(parents=True)
    context.write_text('{"type":"FeatureCollection","features":[]}')
    with pytest.raises(ValueError, match="context edition differs"):
        publish(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_admitted_context_preserves_two_records_owned_by_one_site(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for source in (
        LINEAGE,
        PREPARED / "dataset-53995.json",
        PREPARED / "dataset-54001.json",
    ):
        destination = tmp_path / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.symlink_to(REPOSITORY / source)
    context = tmp_path / SEAD
    context.parent.mkdir(parents=True)
    owner = json.loads((REPOSITORY / PREPARED / "dataset-53995.json").read_bytes())
    features = [
        {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [owner["longitude"], owner["latitude"]],
            },
            "properties": {
                "record_id": identity,
                "site_uuid": "shared-site",
                "time_start_bp": 50,
                "time_end_bp": 100,
            },
        }
        for identity in ("first", "second")
    ]
    for duplicate in (False, True):
        payload = json.dumps(
            {
                "type": "FeatureCollection",
                "features": features + ([features[0]] if duplicate else []),
            }
        ).encode()
        context.write_bytes(payload)
        monkeypatch.setattr(
            swedish_lake_trajectory, "SEAD_SHA256", hashlib.sha256(payload).hexdigest()
        )
        if duplicate:
            with pytest.raises(ValueError, match="repeats feature identity"):
                publish(tmp_path, tmp_path / "duplicate")
            assert not (tmp_path / "duplicate").exists()
        else:
            report = publish(tmp_path, tmp_path / "valid")
            assert report["transition_count"] == 48
            first, second = report["windows"][:2]
            for window, expected in ((first, (0, 0)), (second, (2, 1))):
                bus = window["observations"]["BUS"]["sead_chronology_context"]
                assert bus["10km_neotoma_point"] == dict(
                    zip(
                        ("dated_feature_count", "distinct_site_count"),
                        expected,
                        strict=True,
                    )
                )
