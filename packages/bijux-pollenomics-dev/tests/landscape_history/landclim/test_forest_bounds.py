"""Bounds for the ambiguous modeled Betula classification."""

from collections.abc import Sequence

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.forest_bounds import bound_changes


def weighted_mean(values: Sequence[float], weights: Sequence[float]) -> float:
    """Calculate an independent area-weighted mean."""
    return sum(w * v for w, v in zip(weights, values, strict=True)) / sum(weights)


def test_shared_and_independent_endpoints_and_reversal() -> None:
    """Check per-cell endpoints, independent dates and sign reversal."""
    # area, other tree cover before and after, Betula before and after
    cells = [(1.0, 40.0, 45.0, 20.0, 5.0), (1.0, 50.0, 45.0, 0.0, 10.0)]
    result = bound_changes(cells)
    assert result["shared_fraction_pp"] == pytest.approx((-7.5, 5.0))
    assert result["independent_fractions_pp"] == pytest.approx((-10.0, 7.5))
    reverse = bound_changes([(w, b, a, y, x) for w, a, b, x, y in cells])
    assert reverse["shared_fraction_pp"] == pytest.approx(
        (-result["shared_fraction_pp"][1], -result["shared_fraction_pp"][0])
    )
    assert reverse["independent_fractions_pp"] == pytest.approx(
        (-result["independent_fractions_pp"][1], -result["independent_fractions_pp"][0])
    )


def test_no_betula_collapses_both_bounds() -> None:
    """A zero Betula contribution collapses both intervals."""
    result = bound_changes([(2.0, 30.0, 40.0, 0.0, 0.0)])
    assert result["shared_fraction_pp"] == pytest.approx((10, 10))
    assert result["independent_fractions_pp"] == pytest.approx((10, 10))


def test_bounds_against_published_taxon_members() -> None:
    """Independently evaluate every recent endpoint from source archive members."""
    import csv
    import io
    import math
    from pathlib import Path
    from zipfile import ZipFile

    from bijux_pollenomics_dev.landscape_history.landclim.classification import GROUPS
    from bijux_pollenomics_dev.landscape_history.landclim.forest_bounds import (
        summarize_bounds,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
        WINDOWS,
        load_cells,
    )

    root = Path.cwd()
    cells = load_cells(root)
    with ZipFile(root / "data/landclim/raw/landclim_ii_reveals_results.zip") as archive:
        tables = []
        for window in range(1, 9):
            name = f"LANDCLIMII.RV.means.JUN2021/TW{window}.RV.estimates.jun21.csv"
            with archive.open(name) as stream:
                tables.append(
                    {
                        row["LCGRID_ID"]: row
                        for row in csv.DictReader(
                            io.TextIOWrapper(stream, encoding="utf-8-sig")
                        )
                    }
                )
    taxa = [
        taxon
        for group in ("conifers", "broadleaved_trees")
        for taxon in GROUPS[group]
        if taxon != "Betula"
    ]
    for i in range(7):
        rows = summarize_bounds(cells, WINDOWS[i + 1], WINDOWS[i])
        for row in rows:
            ids = row["grid_ids"]
            if not ids:
                assert row["bounds"] is None
                continue
            weights = [
                math.cos(math.radians(float(tables[i][g]["latDD"]))) for g in ids
            ]
            old, new = tables[i + 1], tables[i]
            base = [sum(float(new[g][t]) - float(old[g][t]) for t in taxa) for g in ids]
            betula = [(float(old[g]["Betula"]), float(new[g]["Betula"])) for g in ids]
            shared = (
                weighted_mean(
                    [d + min(b - a, 0) for d, (a, b) in zip(base, betula, strict=True)],
                    weights,
                ),
                weighted_mean(
                    [d + max(b - a, 0) for d, (a, b) in zip(base, betula, strict=True)],
                    weights,
                ),
            )
            varying = (
                weighted_mean(
                    [d - a for d, (a, _) in zip(base, betula, strict=True)], weights
                ),
                weighted_mean(
                    [d + b for d, (_, b) in zip(base, betula, strict=True)], weights
                ),
            )
            assert row["bounds"]["shared_fraction_pp"] == pytest.approx(
                shared, abs=1e-10
            )
            assert row["bounds"]["independent_fractions_pp"] == pytest.approx(
                varying, abs=1e-10
            )


def test_reader_values_match_source_computation() -> None:
    """Match the published reader table to the selected source calculation."""
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.forest_bounds import (
        summarize_bounds,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
        WINDOWS,
        load_cells,
    )

    report = (
        Path.cwd() / "reports/science/swedish-landscape-history/methods.md"
    ).read_text()
    rows = summarize_bounds(load_cells(Path.cwd()), WINDOWS[1], WINDOWS[0])
    for row in rows[2:]:
        band = f"{row['south_latitude']}–{row['north_latitude']}°N"
        if row["bounds"] is None:
            assert f"| {band} | none | unavailable | unavailable |" in report
            continue

        def display(pair: tuple[float, float]) -> str:
            """Render signed bounds at reader precision."""
            return " to ".join(f"{x:+.3f}".replace("-", "−") for x in pair)

        ids = ", ".join(row["grid_ids"])
        shared = display(row["bounds"]["shared_fraction_pp"])
        variable = display(row["bounds"]["independent_fractions_pp"])
        assert f"| {band} | {ids} | {shared} | {variable} |" in report
