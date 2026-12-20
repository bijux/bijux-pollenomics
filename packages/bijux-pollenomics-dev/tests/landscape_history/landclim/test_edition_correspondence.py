"""Cross-edition comparisons retain support and distinguish source units."""

from typing import Any, cast

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import join


def entry(value: float, *, unit: str = "proportion_of_grid_cell") -> dict[str, object]:
    return {"grid": "1", "mean": value, "se": 0.1, "unit": unit, "status": "eligible"}


def paired_row(
    cell: str, window: str, value: float, quality: str | None = None
) -> dict[str, object]:
    key = (cell, window)
    return join(
        {key: entry(0)},
        {key: {**entry(value, unit="percentage_cover"), "quality": quality}},
    )[0]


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
        if "features" not in source:
            return source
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
        paired_row(cell, window, value)
        for cell, value in (("a", 1.0), ("b", 9.0))
        for window in WINDOWS
    ]
    key = ("b", WINDOWS[-1])
    rows[-1] = join({}, {key: entry(9, unit="percentage_cover")})[0]
    result = common_support(rows)
    assert result["complete_cell_ids"] == ["a"]
    assert result["excluded_cells"] == [
        {
            "physical_cell": "b",
            "unavailable_windows": [
                {
                    "window": WINDOWS[-1],
                    "status": "missing_landclim_i",
                    "unavailable_editions": [
                        {"edition": "landclim_i", "status": "missing", "reason": None}
                    ],
                }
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

    row = paired_row("a", WINDOWS[0], 1.0)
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

    rows = [paired_row("a", window, 1.0) for window in WINDOWS[:-1]]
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
        paired_row(cell, window, value, quality)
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

    rows = [paired_row("incomplete", window, 2.0, "high") for window in WINDOWS[:-1]]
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


def test_ineligible_first_is_not_subtracted_or_included_in_common_support() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        WINDOWS,
        common_support,
    )

    first = {
        ("cell", window): {
            **entry(0.2),
            "status": "invalid",
            "mean": "malformed",
            "reason": "first source refused",
        }
        for window in WINDOWS
    }
    second = {
        ("cell", window): entry(30, unit="percentage_cover") for window in WINDOWS
    }
    rows = join(first, second)
    assert all(
        row["status"] == "landclim_i_invalid" and row["difference_pp"] is None
        for row in rows
    )
    assert rows[0]["landclim_i"]["mean"] == "malformed"
    support = common_support(rows)
    assert support["complete_cell_ids"] == [] and support["paired_rows"] == 0
    assert support["excluded_cells"][0]["unavailable_windows"][0][
        "unavailable_editions"
    ] == [
        {"edition": "landclim_i", "status": "invalid", "reason": "first source refused"}
    ]


def test_second_and_both_ineligible_keep_each_reason() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        common_support,
    )

    key = ("cell", "0-100 BP")
    first = {
        **entry(0.2),
        "status": "no_data",
        "mean": None,
        "reason": "no first observation",
    }
    second = {
        **entry(30, unit="percentage_cover"),
        "status": "invalid",
        "mean": "bad",
        "reason": "second uncertainty refused",
    }
    only_second = join({key: entry(0.2)}, {key: second})[0]
    assert (
        only_second["status"] == "landclim_ii_invalid"
        and only_second["difference_pp"] is None
    )
    both = join({key: first}, {key: second})[0]
    assert (
        both["status"] == "both_editions_ineligible" and both["difference_pp"] is None
    )
    reasons = both["unavailable_editions"]
    assert reasons == [
        {
            "edition": "landclim_i",
            "status": "no_data",
            "reason": "no first observation",
        },
        {
            "edition": "landclim_ii",
            "status": "invalid",
            "reason": "second uncertainty refused",
        },
    ]
    assert (
        common_support([both])["excluded_cells"][0]["unavailable_windows"][0][
            "unavailable_editions"
        ]
        == reasons
    )


def test_missing_and_ineligible_sources_are_distinct_and_preserved() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        common_support,
    )

    key = ("cell", "0-100 BP")
    second = {
        **entry(30, unit="percentage_cover"),
        "status": "no_data",
        "mean": None,
        "reason": "no second data",
    }
    row = join({}, {key: second})[0]
    assert row["status"] == "missing_landclim_i"
    assert row["unavailable_editions"] == [
        {"edition": "landclim_i", "status": "missing", "reason": None},
        {"edition": "landclim_ii", "status": "no_data", "reason": "no second data"},
    ]
    assert (
        common_support([row])["excluded_cells"][0]["unavailable_windows"][0][
            "unavailable_editions"
        ]
        == row["unavailable_editions"]
    )
    both = join({key: cast(Any, None)}, {})[0]
    assert both["status"] == "missing_both_editions" and both["difference_pp"] is None


def test_unknown_status_and_forged_paired_rows_are_refused() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
        common_support,
    )

    key = ("cell", "0-100 BP")
    with pytest.raises(ValueError, match="source status"):
        join(
            {key: {**entry(0.2), "status": "unknown"}},
            {key: entry(30, unit="percentage_cover")},
        )
    with pytest.raises(ValueError, match="source value"):
        join({key: entry(10**1000)}, {key: entry(30, unit="percentage_cover")})
    row = join(
        {key: {**entry(0.2), "status": "invalid"}},
        {key: entry(30, unit="percentage_cover")},
    )[0]
    row["status"], row["difference_pp"] = "paired", 10.0
    with pytest.raises(ValueError, match="differs from edition records"):
        common_support([row])
    with pytest.raises(ValueError, match="edition records are required"):
        common_support(
            [
                {
                    "physical_cell": "cell",
                    "window": "0-100 BP",
                    "status": "paired",
                    "difference_pp": 10.0,
                }
            ]
        )
