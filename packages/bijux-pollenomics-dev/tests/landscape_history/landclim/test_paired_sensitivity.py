"""Check matched modeled cover and source/support refusals."""

from __future__ import annotations

from copy import deepcopy
import csv
from dataclasses import replace
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.indicators.inputs import (
    BaseRow,
    read_base_rows,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
    CellWindow,
    load_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.paired_sensitivity import analyze

Sources = tuple[tuple[CellWindow, ...], list[BaseRow], list[dict[str, str]]]


@pytest.fixture(scope="module")
def sources() -> Sources:
    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    cells = load_cells(root)
    rows = read_base_rows(
        root / "reports/science/swedish-landscape-history/trajectories.csv"
    )
    with (
        root / "reports/science/swedish-landscape-history/cell-dispositions.csv"
    ).open(newline="") as stream:
        dispositions = list(csv.DictReader(stream))
    return cells, rows, dispositions


def test_matched_and_changing_support_keep_fixed_gap(sources: Sources) -> None:
    results = analyze(*sources)
    south = next(r for r in results if r["band_count"] == 5 and r["band_index"] == 0)
    north = next(r for r in results if r["band_count"] == 5 and r["band_index"] == 3)
    assert south["matched_grid_ids"] == [
        "779",
        "829",
        "830",
        "831",
        "832",
        "878",
        "880",
        "882",
    ]
    assert south["fixed_recent_grid_ids"] == south["matched_grid_ids"]
    assert south["metrics"]["source_OL"]["matched_change_pp"] == pytest.approx(
        -11.3156570213
    )
    assert south["metrics"]["cereals"]["matched_change_pp"] == pytest.approx(
        -3.1178531211
    )
    assert south["metrics"]["source_OL"]["sign_counts"] == {
        "negative": 6,
        "zero": 0,
        "positive": 2,
    }
    assert south["metrics"]["source_OL"]["leave_one_out_range_pp"] == pytest.approx(
        [-13.8299317117, -8.9903990986]
    )
    assert north["matched_grid_ids"] == ["1235", "1336"]
    assert north["fixed_recent_grid_ids"] == []
    assert north["fixed_recent_status"] == "unavailable"
    assert north["matched_quality"] == {"high": 0, "low": 2}
    assert north["metrics"]["source_OL"]["matched_change_pp"] == pytest.approx(
        0.0122765827
    )
    assert north["metrics"]["source_OL"]["available_change_pp"] == pytest.approx(
        -2.7145608168
    )
    assert north["metrics"]["cereals"]["matched_change_pp"] == pytest.approx(
        0.2724612979
    )


@pytest.mark.parametrize("drift", ["duplicate", "missing", "mask", "value", "support"])
def test_changed_cell_identity_or_support_is_refused(
    sources: Sources, drift: str
) -> None:
    cells, rows, dispositions = sources
    rows, dispositions = deepcopy(rows), deepcopy(dispositions)
    if drift == "duplicate":
        dispositions.append(dict(dispositions[0]))
    elif drift == "missing":
        dispositions.pop()
    elif drift == "mask":
        dispositions[0]["status"] = "invalid"
    elif drift == "value":
        dispositions[0]["source_OL"] = "1"
    else:
        selected = next(r for r in rows if r["count"] > 0)
        selected["grid_ids"][0] = "unexpected"
    with pytest.raises(ValueError):
        analyze(cells, rows, dispositions)


def test_matched_grid_cannot_move_longitude_between_windows(sources: Sources) -> None:
    """A matching ID does not prove the two windows cover the same cell."""
    cells, rows, dispositions = sources
    shifted = tuple(
        replace(cell, longitude=cell.longitude + 1)
        if cell.grid_id == "779" and (cell.younger_bp, cell.older_bp) == (0, 100)
        else cell
        for cell in cells
    )
    assert shifted != cells
    updated = deepcopy(dispositions)
    record = next(
        row
        for row in updated
        if row["grid_id"] == "779"
        and row["younger_bp"] == "0"
        and row["older_bp"] == "100"
    )
    record["longitude"] = str(float(record["longitude"]) + 1)
    with pytest.raises(ValueError, match="Source-grid center changes between windows"):
        analyze(shifted, rows, updated)


@pytest.mark.parametrize("axis", ["longitude", "latitude"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_matching_nonfinite_source_coordinates_are_refused(
    sources: Sources, axis: str, value: float
) -> None:
    """Matching disposition text does not make a nonfinite location usable."""
    cells, rows, dispositions = sources
    changed = tuple(
        (
            replace(cell, longitude=value)
            if axis == "longitude"
            else replace(cell, latitude=value)
        )
        if cell.grid_id == "779"
        else cell
        for cell in cells
    )
    updated = deepcopy(dispositions)
    for row in updated:
        if row["grid_id"] == "779":
            row[axis] = str(value)
    with pytest.raises(ValueError):
        analyze(changed, rows, updated)


@pytest.mark.parametrize("axis", ["longitude", "latitude"])
@pytest.mark.parametrize("value", [True, False])
def test_matching_boolean_source_coordinates_are_refused(
    sources: Sources, axis: str, value: bool
) -> None:
    """Boolean truth values are not geographic coordinates."""
    cells, rows, dispositions = sources
    changed = tuple(
        (
            replace(cell, longitude=value)
            if axis == "longitude"
            else replace(cell, latitude=value)
        )
        if cell.grid_id == "779"
        else cell
        for cell in cells
    )
    updated = deepcopy(dispositions)
    for row in updated:
        if row["grid_id"] == "779":
            row[axis] = str(float(value))
    with pytest.raises(ValueError):
        analyze(changed, rows, updated)


def test_matched_grid_cannot_move_latitude_within_band(sources: Sources) -> None:
    """A reconciled per-window latitude still cannot describe a moved grid."""
    cells, rows, dispositions = sources
    changed = tuple(
        replace(cell, latitude=cell.latitude + 0.001)
        if cell.grid_id == "779" and (cell.younger_bp, cell.older_bp) == (0, 100)
        else cell
        for cell in cells
    )
    updated = deepcopy(dispositions)
    record = next(
        row
        for row in updated
        if row["grid_id"] == "779"
        and row["younger_bp"] == "0"
        and row["older_bp"] == "100"
    )
    record["latitude"] = str(float(record["latitude"]) + 0.001)
    with pytest.raises(ValueError):
        analyze(changed, rows, updated)


@pytest.mark.parametrize("window", [(350, 700), (5700, 6200)])
def test_fixed_grid_cannot_move_in_another_window(
    sources: Sources, window: tuple[int, int]
) -> None:
    """A fixed cohort must retain each grid center across its source windows."""
    from bijux_pollenomics_dev.landscape_history.landclim.indicators.analysis import (
        derive_rows,
    )

    cells, rows, _ = sources
    changed = tuple(
        replace(cell, longitude=cell.longitude + 1)
        if cell.grid_id == "779" and (cell.younger_bp, cell.older_bp) == window
        else cell
        for cell in cells
    )
    assert changed != cells
    with pytest.raises(ValueError, match="Source-grid center changes between windows"):
        derive_rows(changed, rows)


@pytest.mark.parametrize("axis", ["longitude", "latitude"])
@pytest.mark.parametrize(
    "value", [float("nan"), float("inf"), float("-inf"), True, False]
)
def test_shared_fixed_cohort_refuses_invalid_center(
    sources: Sources, axis: str, value: float
) -> None:
    """The shared cohort reader applies the same coordinate type rules as the loader."""
    from bijux_pollenomics_dev.landscape_history.landclim.indicators.analysis import (
        derive_rows,
    )

    cells, rows, _ = sources
    changed = tuple(
        (
            replace(cell, longitude=value)
            if axis == "longitude"
            else replace(cell, latitude=value)
        )
        if cell.grid_id == "779"
        else cell
        for cell in cells
    )
    with pytest.raises(ValueError, match="Invalid source-grid center"):
        derive_rows(changed, rows)


def test_fixed_grid_cannot_move_latitude_in_another_window(sources: Sources) -> None:
    """The shared cohort reader refuses even a small within-band movement."""
    from bijux_pollenomics_dev.landscape_history.landclim.indicators.analysis import (
        derive_rows,
    )

    cells, rows, _ = sources
    changed = tuple(
        replace(cell, latitude=cell.latitude + 0.001)
        if cell.grid_id == "779" and (cell.younger_bp, cell.older_bp) == (350, 700)
        else cell
        for cell in cells
    )
    with pytest.raises(ValueError, match="Source-grid center changes between windows"):
        derive_rows(changed, rows)


def test_input_pin_change_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity

    monkeypatch.setattr(paired_sensitivity, "_pins", lambda _: {"changed": "digest"})
    with pytest.raises(ValueError, match="identity changed"):
        paired_sensitivity.diagnostic(tmp_path)


@pytest.mark.parametrize("cereal_components", [False, True])
def test_cli_prints_verified_json_without_writing(
    sources: Sources, tmp_path: Path, cereal_components: bool
) -> None:
    import json
    import subprocess
    import sys

    import bijux_pollenomics
    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    source_root = Path(paired_sensitivity.__file__).resolve().parents[3]
    host_root = Path(bijux_pollenomics.__file__).resolve().parents[1]
    env = dict(
        os.environ,
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=os.pathsep.join(map(str, (source_root, host_root))),
    )
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.landscape_history.landclim.paired_sensitivity",
            "--repository",
            str(root),
            *(["--cereal-components"] if cereal_components else []),
        ],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    value = json.loads(result.stdout)
    assert len(value["bands"]) == 15
    assert value["schema_version"].endswith(".v2" if cereal_components else ".v1")
    assert ("rye" in value["bands"][0]["metrics"]) is cereal_components
    assert value["input_sha256"] == paired_sensitivity.PINS
    assert "937075" in value["source_attribution"]
    assert list(tmp_path.iterdir()) == []


def test_component_changes_match_independent_cell_arithmetic(sources: Sources) -> None:
    """Compare every band to direct paired native values and cosine weights."""
    from math import cos, fsum, radians

    cells, rows, dispositions = sources
    baseline = analyze(cells, rows, dispositions)
    extended = analyze(cells, rows, dispositions, cereal_components=True)
    by_key = {(cell.grid_id, cell.younger_bp, cell.older_bp): cell for cell in cells}
    for base, result in zip(baseline, extended, strict=True):
        for key in base:
            if key != "metrics":
                assert result[key] == base[key]
        for metric in ("source_OL", "cereals"):
            assert result["metrics"][metric] == base["metrics"][metric]
        ids = result["matched_grid_ids"]
        for metric, native in (("rye", "Secale"), ("other_cereals", "Cerealia.t")):
            metric_result = result["metrics"][metric]
            old = [by_key[grid, 100, 350] for grid in ids]
            new = [by_key[grid, 0, 100] for grid in ids]
            changes = [
                b.estimates[native] - a.estimates[native]
                for a, b in zip(old, new, strict=True)
            ]
            weights = [cos(radians(cell.latitude)) for cell in old]
            for field, cohort, window in (
                (
                    "available_older_mean",
                    result["older_available_grid_ids"],
                    (100, 350),
                ),
                (
                    "available_younger_mean",
                    result["younger_available_grid_ids"],
                    (0, 100),
                ),
                (
                    "fixed_recent_older_mean",
                    result["fixed_recent_grid_ids"],
                    (100, 350),
                ),
                (
                    "fixed_recent_younger_mean",
                    result["fixed_recent_grid_ids"],
                    (0, 100),
                ),
            ):
                selected = [by_key[grid, *window] for grid in cohort]
                if not selected:
                    assert metric_result[field] is None
                else:
                    ws = [cos(radians(cell.latitude)) for cell in selected]
                    expected_mean = fsum(
                        w * cell.estimates[native]
                        for w, cell in zip(ws, selected, strict=True)
                    ) / fsum(ws)
                    assert metric_result[field] == pytest.approx(
                        expected_mean, abs=1e-11
                    )
            assert metric_result["cell_changes_pp"] == dict(
                zip(ids, changes, strict=True)
            )
            assert metric_result["sign_counts"] == {
                "negative": sum(value < 0 for value in changes),
                "zero": sum(value == 0 for value in changes),
                "positive": sum(value > 0 for value in changes),
            }
            if not ids:
                assert metric_result["matched_change_pp"] is None
                assert metric_result["leave_one_out_range_pp"] is None
                continue
            expected = fsum(
                w * d for w, d in zip(weights, changes, strict=True)
            ) / fsum(weights)
            assert metric_result["matched_change_pp"] == pytest.approx(
                expected, abs=1e-11
            )
            for index, grid in enumerate(ids):
                if len(ids) == 1:
                    assert metric_result["leave_one_out_change_pp"] == {}
                    break
                remaining = [j for j in range(len(ids)) if j != index]
                leave_out = fsum(weights[j] * changes[j] for j in remaining) / fsum(
                    weights[j] for j in remaining
                )
                assert metric_result["leave_one_out_change_pp"][grid] == pytest.approx(
                    leave_out, abs=1e-11
                )
        rye, other, cereals = (
            result["metrics"][key]["matched_change_pp"]
            for key in ("rye", "other_cereals", "cereals")
        )
        if rye is not None and other is not None:
            assert rye + other == pytest.approx(cereals, abs=1e-10)


def test_southern_cereal_component_influence_and_northern_gap(sources: Sources) -> None:
    """Keep component influence separate from the unavailable fixed cohort."""
    results = analyze(*sources, cereal_components=True)
    south = next(r for r in results if r["band_count"] == 5 and r["band_index"] == 0)
    north = next(r for r in results if r["band_count"] == 5 and r["band_index"] == 3)
    rye = south["metrics"]["rye"]
    other = south["metrics"]["other_cereals"]
    assert rye["matched_older_mean"] == pytest.approx(4.0905097421)
    assert rye["matched_younger_mean"] == pytest.approx(1.0702396517)
    assert rye["cell_changes_pp"]["829"] == pytest.approx(-17.0012060431)
    assert rye["leave_one_out_change_pp"]["829"] == pytest.approx(-1.0076560732)
    assert other["matched_change_pp"] == pytest.approx(-0.0975830307)
    assert other["leave_one_out_range_pp"] == pytest.approx(
        [-0.2964392117, 0.1758321034]
    )
    assert north["fixed_recent_status"] == "unavailable"
    assert north["metrics"]["rye"]["fixed_recent_older_mean"] is None
    assert north["metrics"]["other_cereals"]["fixed_recent_younger_mean"] is None


def test_component_source_drift_is_refused(sources: Sources) -> None:
    """Changed source cereal values cannot bypass the baseline reconciliation."""
    cells, rows, dispositions = deepcopy(sources)
    cell = next(item for item in cells if item.status == "eligible")
    cell.estimates["Secale"] += 1
    with pytest.raises(ValueError):
        analyze(cells, rows, dispositions, cereal_components=True)


def test_offsetting_component_swap_is_caller_data_not_authenticated(
    sources: Sources,
) -> None:
    """Preserve one coherent caller dataset without claiming component identity."""
    cells, rows, dispositions = sources
    original = analyze(cells, rows, dispositions, cereal_components=True)
    altered_cells = deepcopy(cells)
    cell = next(
        item
        for item in altered_cells
        if item.grid_id == "829" and (item.younger_bp, item.older_bp) == (0, 100)
    )
    cell.estimates["Secale"] += 1
    cell.estimates["Cerealia.t"] -= 1
    altered = analyze(altered_cells, rows, dispositions, cereal_components=True)
    before = next(r for r in original if r["band_count"] == 5 and r["band_index"] == 0)
    after = next(r for r in altered if r["band_count"] == 5 and r["band_index"] == 0)
    assert before["metrics"]["cereals"] == after["metrics"]["cereals"]
    for metric, sign in (("rye", 1), ("other_cereals", -1)):
        old = before["metrics"][metric]
        new = after["metrics"][metric]
        delta = new["matched_younger_mean"] - old["matched_younger_mean"]
        assert delta * sign > 0
        assert new["matched_change_pp"] - old["matched_change_pp"] == pytest.approx(
            delta
        )
        for cohort in ("available", "fixed_recent"):
            assert new[f"{cohort}_younger_mean"] - old[
                f"{cohort}_younger_mean"
            ] == pytest.approx(delta)
        assert new["cell_changes_pp"]["829"] - old["cell_changes_pp"][
            "829"
        ] == pytest.approx(sign)


def test_component_diagnostic_refuses_changed_source_pin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The source-bound entry point refuses component source identity drift."""
    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity

    monkeypatch.setattr(paired_sensitivity, "_pins", lambda _: {"changed": "digest"})
    with pytest.raises(ValueError, match="identity changed"):
        paired_sensitivity.diagnostic(tmp_path, cereal_components=True)


def test_country_mode_requires_optional_geometry_but_default_does_not(
    sources: Sources, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A missing optional backend affects only the requested country analysis."""
    import importlib
    from types import ModuleType

    from bijux_pollenomics_dev.landscape_history.landclim import country_weights
    from bijux_pollenomics_dev.landscape_history.landclim.paired_sensitivity import (
        diagnostic,
    )

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    original = importlib.import_module

    def missing_shapely(name: str) -> ModuleType:
        if name == "shapely":
            raise ModuleNotFoundError(name)
        return original(name)

    monkeypatch.setattr(country_weights, "import_module", missing_shapely)
    assert diagnostic(root)["schema_version"].endswith(".v1")
    with pytest.raises(ValueError, match="optional geospatial dependencies"):
        diagnostic(root, country_weights=True)


def test_retained_reader_preserves_historical_identity() -> None:
    """Keep the current reader bound to the diagnostic's retained source."""
    import hashlib

    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    expected = "08175b173c2a3a671163739ad0988e72dca9647a29951e1c2cca54bf75780c3e"
    assert paired_sensitivity.PINS[paired_sensitivity.SOURCE_READER] == expected
    assert (
        hashlib.sha256(
            (root / paired_sensitivity.SOURCE_READER).read_bytes()
        ).hexdigest()
        == expected
    )


@pytest.mark.parametrize("mutation", ["component_means", "component_standard_error"])
def test_source_diagnostic_refuses_changed_published_components(
    sources: Sources, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    """Source correspondence catches changes hidden by aggregate cereals."""
    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    cells, _, _ = sources
    altered = deepcopy(cells)
    cell = next(
        item
        for item in altered
        if item.grid_id == "829" and (item.younger_bp, item.older_bp) == (0, 100)
    )
    if mutation == "component_means":
        cell.estimates["Secale"] += 1
        cell.estimates["Cerealia.t"] -= 1
    else:
        cell.standard_errors["Secale"] += 1
    monkeypatch.setattr(paired_sensitivity, "load_cells", lambda _: altered)
    monkeypatch.setattr(
        paired_sensitivity, "analyze", lambda *_a, **_kw: pytest.fail("model ran")
    )
    with pytest.raises(ValueError, match="published source values differ.*829"):
        paired_sensitivity.diagnostic(root, cereal_components=True)


def test_source_diagnostic_keeps_paired_and_leave_one_out_results(
    sources: Sources,
) -> None:
    """Source-qualified consumer retains the actual matched-cell calculations."""
    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    actual = paired_sensitivity.diagnostic(root, cereal_components=True)
    expected = analyze(*sources, cereal_components=True)
    assert actual["bands"] == expected
    assert "reconciled" in actual["component_identity_scope"]
    assert (
        "data/landclim/raw/landclim_ii_reveals_results.zip"
        in actual["published_source_sha256"]
    )
    assert (
        "data/landclim/provenance/landclim-raw-predecessor.json"
        in actual["published_source_sha256"]
    )


def test_source_diagnostic_without_country_weights_does_not_read_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    boundary = root / paired_sensitivity.COUNTRY_BOUNDARY
    original_read_bytes = Path.read_bytes

    def read_bytes(path: Path) -> bytes:
        if path == boundary:
            pytest.fail("unweighted diagnostic read the country boundary")
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    result = paired_sensitivity.diagnostic(root, cereal_components=True)
    assert len(result["bands"]) == 15
    assert paired_sensitivity.COUNTRY_BOUNDARY not in result["published_source_sha256"]


def test_exact_matched_and_exclusion_bounds_on_retained_cells(sources: Sources) -> None:
    from decimal import Decimal

    from bijux_pollenomics_dev.landscape_history.landclim.paired_arithmetic import (
        verify_bands,
    )

    actual = analyze(*sources, cereal_components=True)
    verified = verify_bands(sources[0], actual)
    south = next(r for r in verified if r["band_count"] == 5 and r["band_index"] == 0)
    north = next(r for r in actual if r["band_count"] == 5 and r["band_index"] == 3)
    bounds = south["metrics"]["other_cereals"]
    lower, upper = (Decimal(value) for value in bounds["matched_change_pp"])
    assert Decimal("-0.097584") < lower <= upper < Decimal("-0.097583")
    assert upper - lower <= Decimal("0.000000000001")
    assert set(bounds["leave_one_out_change_pp"]) == set(south["matched_grid_ids"])
    assert north["fixed_recent_grid_ids"] == []
    assert north["metrics"]["source_OL"]["fixed_recent_older_mean"] is None
    corrupted = deepcopy(actual)
    next(row for row in corrupted if row["matched_grid_ids"])["matched_grid_ids"].pop()
    with pytest.raises(ValueError, match="grid/window support differs"):
        verify_bands(sources[0], corrupted)
    with pytest.raises(ValueError, match="band roster differs"):
        verify_bands(sources[0], actual[:-1])


def test_exact_arithmetic_requires_the_same_unique_support_and_weights() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.paired_arithmetic import (
        verify_matched_arithmetic,
    )

    older = [("a", 2.0, 10.0), ("b", 1.0, 20.0)]
    younger = [("a", 2.0, 13.0), ("b", 1.0, 17.0)]
    exclusions = {"a": -3.0, "b": 3.0}
    expected_means = (40 / 3, 43 / 3)
    assert verify_matched_arithmetic(
        older, younger[::-1], 1.0, exclusions, reported_means=expected_means
    ) == {
        "matched_change_pp": ["1.000000000000", "1.000000000000"],
        "leave_one_out_change_pp": {
            "a": ["-3.000000000000", "-3.000000000000"],
            "b": ["3.000000000000", "3.000000000000"],
        },
    }
    with pytest.raises(ValueError, match="supports differ"):
        verify_matched_arithmetic(
            older, younger[1:], 1.0, exclusions, reported_means=expected_means
        )
    with pytest.raises(ValueError, match="duplicate grid"):
        verify_matched_arithmetic(
            older, [younger[0]] * 2, 1.0, exclusions, reported_means=expected_means
        )
    with pytest.raises(ValueError, match="weights differ"):
        verify_matched_arithmetic(
            older,
            [("a", 3.0, 13.0), younger[1]],
            1.0,
            exclusions,
            reported_means=expected_means,
        )
    with pytest.raises(ValueError, match="grid exclusions differ"):
        verify_matched_arithmetic(
            older,
            younger,
            1.0,
            dict.fromkeys(exclusions, 1.0),
            reported_means=expected_means,
        )
    with pytest.raises(ValueError, match="endpoint means differ"):
        verify_matched_arithmetic(
            older, younger, 1.0, exclusions, reported_means=(43 / 3, 46 / 3)
        )
    assert (
        verify_matched_arithmetic([], [], None, {}, reported_means=(None, None))[
            "matched_change_pp"
        ]
        is None
    )
