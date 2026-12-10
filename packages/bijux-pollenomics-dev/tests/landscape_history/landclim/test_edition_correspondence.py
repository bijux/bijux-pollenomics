"""Cross-edition comparisons retain support and distinguish source units."""

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import join


def entry(value: float, *, unit: str = "proportion_of_grid_cell") -> dict[str, object]:
    return {"grid": "1", "mean": value, "se": 0.1, "unit": unit, "status": "eligible"}


def test_explicit_fraction_to_percentage_and_missing() -> None:
    first = {("14,60,15,61", "0-100 BP"): entry(0.25)}
    second = {
        ("14,60,15,61", "0-100 BP"): entry(30, unit="percentage_cover"),
        ("15,60,16,61", "0-100 BP"): entry(10, unit="percentage_cover"),
    }
    rows = join(first, second)
    assert rows[0]["difference_pp"] == 5
    assert rows[1]["difference_pp"] is None
    assert rows[1]["status"] == "missing_landclim_i"


def test_refuses_wrong_unit() -> None:
    first = {("14,60,15,61", "0-100 BP"): entry(25, unit="percentage_cover")}
    second = {("14,60,15,61", "0-100 BP"): entry(30, unit="percentage_cover")}
    with pytest.raises(ValueError, match="unit"):
        join(first, second)


def test_actual_source_inventory() -> None:
    from collections import Counter
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        inspect,
    )

    root = Path(__file__).resolve().parents[5]
    result = inspect(root)
    rows = result["rows"]
    assert len(rows) == 135
    assert Counter(row["status"] for row in rows) == {
        "paired": 117,
        "missing_landclim_i": 13,
        "missing_landclim_ii": 5,
    }
    assert [r["dispositions"]["paired"] for r in result["windows"]] == [
        22,
        24,
        24,
        24,
        23,
    ]
    assert result["windows"][0]["median_difference_pp"] == pytest.approx(
        5.554437880052049
    )
    assert all(
        row["landclim_i"]["locator"]["mean"]["row"] > 0
        for row in rows
        if row["landclim_i"] is not None
    )


@pytest.mark.parametrize(
    "mutation", ["unit", "value", "missing", "duplicate", "geometry"]
)
def test_refuses_mutated_normalized_landclim_i(
    monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    import json
    from pathlib import Path
    from types import SimpleNamespace

    from bijux_pollenomics_dev.landscape_history.landclim import edition_correspondence

    def changed(content: str) -> object:
        source = json.loads(content)
        features = source["features"]
        index = next(
            i
            for i, f in enumerate(features)
            if f["properties"].get("dataset_id") == "897303"
            and f["properties"].get("country") == "Sweden"
        )
        feature = features[index]
        if mutation == "unit":
            feature["properties"]["value_unit"] = "percentage_cover"
        elif mutation == "value":
            feature["properties"]["reconstruction_values"]["land_cover_types"][
                "Open Grass/Herb"
            ] += 0.1
        elif mutation == "missing":
            features.pop(index)
        elif mutation == "duplicate":
            features.append(feature)
        else:
            feature["geometry"]["coordinates"][0][1][0] += 0.25
        return source

    monkeypatch.setattr(edition_correspondence, "json", SimpleNamespace(loads=changed))
    root = Path(__file__).resolve().parents[5]
    with pytest.raises(ValueError):
        edition_correspondence.inspect(root)


def test_refused_source_retains_unavailable_values() -> None:
    first = {("cell", "0-100 BP"): entry(0.25)}
    second = {
        ("cell", "0-100 BP"): {
            "grid": "1",
            "mean": None,
            "se": None,
            "unit": "percentage_cover",
            "status": "no_data",
        }
    }
    row = join(first, second)[0]
    assert row["status"] == "landclim_ii_no_data" and row["difference_pp"] is None
    assert row["landclim_ii"]["mean"] is None


def test_nearby_physical_cells_do_not_alias() -> None:
    from bijux_pollenomics.collection.sources.landclim.time_windows.landclim_i_cells import (
        physical_cell_key,
    )

    def cell(west: float) -> dict[str, object]:
        return {
            "type": "Polygon",
            "coordinates": [
                [[west, 60], [west + 1, 60], [west + 1, 61], [west, 61], [west, 60]]
            ],
        }

    assert physical_cell_key(cell(14.0)) != physical_cell_key(cell(14.0000001))


def test_common_support_excludes_incomplete_cells_from_every_window() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        WINDOWS,
        common_support,
    )

    rows = [
        {
            "physical_cell": cell,
            "window": window,
            "status": "paired",
            "difference_pp": value,
        }
        for cell, value in (("a", 1.0), ("b", 9.0))
        for window in WINDOWS
    ]
    rows[-1] = {**rows[-1], "status": "missing_landclim_i", "difference_pp": None}
    result = common_support(rows)
    assert result["complete_cell_ids"] == ["a"]
    assert result["excluded_cells"] == [
        {
            "physical_cell": "b",
            "unavailable_windows": [
                {"window": WINDOWS[-1], "status": "missing_landclim_i"}
            ],
        }
    ]
    assert all(
        x["paired_count"] == 1 and x["median_difference_pp"] == 1
        for x in result["windows"]
    )
    assert result["paired_rows"] == len(WINDOWS)


def test_common_support_refuses_duplicate_cell_window() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        WINDOWS,
        common_support,
    )

    row = {
        "physical_cell": "a",
        "window": WINDOWS[0],
        "status": "paired",
        "difference_pp": 1.0,
    }
    with pytest.raises(ValueError, match="Duplicate"):
        common_support([row, dict(row)])


def test_actual_source_common_support_has_stable_denominator() -> None:
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        inspect,
    )

    result = inspect(Path(__file__).resolve().parents[5])
    support = result["common_support"]
    assert support["union_cell_count"] == 27
    assert len(support["complete_cell_ids"]) == 19
    assert len(support["excluded_cells"]) == 8
    assert support["paired_rows"] == 95
    assert [x["paired_count"] for x in support["windows"]] == [19] * 5
    assert [x["median_difference_pp"] for x in support["windows"]] == pytest.approx(
        [
            5.322270907114397,
            6.4066598680918005,
            5.7970841469877,
            2.804431069765201,
            2.322126517657301,
        ]
    )


def test_common_support_missing_window_leaves_empty_cohort() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        WINDOWS,
        common_support,
    )

    rows = [
        {
            "physical_cell": "a",
            "window": window,
            "status": "paired",
            "difference_pp": 1.0,
        }
        for window in WINDOWS[:-1]
    ]
    result = common_support(rows)
    assert result["complete_cell_ids"] == [] and result["paired_rows"] == 0
    assert result["excluded_cells"][0]["unavailable_windows"] == [
        {"window": WINDOWS[-1], "status": "missing_cell_window"}
    ]
    assert all(
        x["paired_count"] == 0
        and x["median_difference_pp"] is None
        and x["minimum_difference_pp"] is None
        and x["maximum_difference_pp"] is None
        for x in result["windows"]
    )


@pytest.mark.parametrize(
    ("status", "difference", "message"),
    [
        ("unrecognized", None, "status"),
        ("missing_landclim_i", 2.0, "remain missing"),
        ("paired", float("nan"), "finite"),
        ("paired", True, "finite"),
    ],
)
def test_common_support_refuses_invalid_dispositions(
    status: str, difference: object, message: str
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        WINDOWS,
        common_support,
    )

    row = {
        "physical_cell": "a",
        "window": WINDOWS[0],
        "status": status,
        "difference_pp": difference,
    }
    with pytest.raises(ValueError, match=message):
        common_support([row])


def test_quality_sensitivity_keeps_mixed_and_missing_out_of_high_cohort() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        WINDOWS,
        quality_sensitivity,
    )

    patterns: dict[str, list[str | None]] = {
        "high": ["high"] * 5,
        "low": ["low"] * 5,
        "mixed": ["low", "high", "high", "high", "high"],
        "unknown": [None, "high", "high", "high", "high"],
    }
    rows = [
        {
            "physical_cell": cell,
            "window": window,
            "status": "paired",
            "difference_pp": value,
            "landclim_ii": {"quality": quality},
        }
        for value, (cell, labels) in enumerate(patterns.items(), start=1)
        for window, quality in zip(WINDOWS, labels, strict=True)
    ]
    result = quality_sensitivity(rows)
    assert result["always_high_cell_ids"] == ["high"]
    assert {
        x["physical_cell"]: x["classification"] for x in result["cell_quality"]
    } == {
        "high": "always_high",
        "low": "always_low",
        "mixed": "mixed",
        "unknown": "unknown",
    }
    assert all(
        x["paired_count"] == 1 and x["median_difference_pp"] == 1
        for x in result["always_high_windows"]
    )
    assert result["excluded_common_support_cells"] == []


def test_quality_sensitivity_cannot_promote_incomplete_cell() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        WINDOWS,
        quality_sensitivity,
    )

    rows = [
        {
            "physical_cell": "incomplete",
            "window": window,
            "status": "paired",
            "difference_pp": 2.0,
            "landclim_ii": {"quality": "high"},
        }
        for window in WINDOWS[:-1]
    ]
    result = quality_sensitivity(rows)
    assert result["always_high_cell_ids"] == []
    assert result["excluded_common_support_cells"][0]["unavailable_windows"] == [
        {"window": WINDOWS[-1], "status": "missing_cell_window"}
    ]
    assert all(x["median_difference_pp"] is None for x in result["always_high_windows"])


def test_actual_landclim_quality_sensitivity() -> None:
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        inspect,
    )

    result = inspect(Path(__file__).resolve().parents[5])["quality_sensitivity"]
    assert len(result["always_high_cell_ids"]) == 10
    latitudes = sorted(
        float(cell.split(",")[1]) + 0.5 for cell in result["always_high_cell_ids"]
    )
    assert all(55.5 <= latitude <= 60.5 for latitude in latitudes[:9])
    assert latitudes[9] == 68.5
    assert len(result["cell_quality"]) == 19
    from collections import Counter

    assert Counter(x["classification"] for x in result["cell_quality"]) == {
        "always_high": 10,
        "always_low": 8,
        "mixed": 1,
    }
    assert [
        x["median_difference_pp"] for x in result["always_high_windows"]
    ] == pytest.approx([5.449248, 8.856218, 7.809382, 1.489515, 8.549383], abs=0.000001)
    assert len(result["excluded_common_support_cells"]) == 8


def test_source_quality_mutation_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    from dataclasses import replace
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim import edition_correspondence
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells

    def changed(repository: Path) -> tuple[object, ...]:
        cells = load_cells(repository)
        first = cells[0]
        replacement = "low" if first.quality == "high" else "high"
        return (replace(first, quality=replacement), *cells[1:])

    monkeypatch.setattr(edition_correspondence, "load_cells", changed)
    with pytest.raises(ValueError, match="quality differs"):
        edition_correspondence.inspect(Path(__file__).resolve().parents[5])
