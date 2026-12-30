"""Bounds for the ambiguous modeled Betula classification."""

from collections.abc import Sequence
from fractions import Fraction
import re
from typing import Any

import numpy as np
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


def test_rounded_bounds_enclose_exact_represented_values() -> None:
    """A rounded endpoint must not exclude the exact represented scenario."""
    cells = [(0.1, 0.0, 0.1, 0.0, 0.0), (0.2, 0.0, 0.2, 0.0, 0.0)]
    expected = sum(Fraction(w) * Fraction(after) for w, _, after, _, _ in cells) / sum(
        Fraction(row[0]) for row in cells
    )
    bounds = bound_changes(cells)
    for lower, upper in (
        bounds["shared_fraction_pp"],
        bounds["independent_fractions_pp"],
    ):
        assert Fraction(lower) <= expected <= Fraction(upper)
        assert lower < upper


def test_shared_interval_is_contained_in_independent_interval() -> None:
    cells = [(0.1, 20.0, 22.0, 10.0, 1.0), (0.2, 30.0, 29.0, 3.0, 9.0)]
    bounds = bound_changes(cells)
    sl, sh = bounds["shared_fraction_pp"]
    il, ih = bounds["independent_fractions_pp"]
    assert il <= sl <= sh <= ih


@pytest.mark.parametrize("scalar", [np.float32, np.longdouble])
def test_numpy_float_inputs_preserve_their_exact_identity(scalar: Any) -> None:
    after = scalar("0.1")
    numerator, denominator = after.as_integer_ratio()
    expected = Fraction(numerator, denominator)
    bounds = bound_changes([(scalar(1), scalar(0), after, scalar(0), scalar(0))])
    low, high = bounds["shared_fraction_pp"]
    assert Fraction(low) <= expected <= Fraction(high)


@pytest.mark.parametrize(
    "row", [(1.0, 1e-20, 0.0, 100.0, 0.0), (1.0, 0.0, 1e-20, 0.0, 100.0)]
)
def test_cover_admission_uses_exact_represented_sum(
    row: tuple[float, float, float, float, float],
) -> None:
    with pytest.raises(ValueError, match="Invalid area or modeled tree"):
        bound_changes([row])


@pytest.mark.parametrize("index", range(5))
@pytest.mark.parametrize("scalar", [bool, np.bool_])
def test_bool_is_not_modeled_area_or_cover(index: int, scalar: Any) -> None:
    values = [1.0, 10.0, 10.0, 0.0, 0.0]
    values[index] = scalar(True)
    with pytest.raises(ValueError, match="Invalid area or modeled tree"):
        bound_changes([tuple(values)])  # type: ignore[list-item]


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


def assert_reader_table(report: str, rows: list[dict[str, Any]]) -> None:
    """Check the entire ordered table inside the unique Betula section."""
    heading = "## Ambiguous Betula and tree-associated change"
    assert report.splitlines().count(heading) == 1
    section = report.split(heading + "\n", 1)[1]
    section = re.split(r"(?m)^## ", section, maxsplit=1)[0]
    lines = [line for line in section.splitlines() if line.startswith("| ")]
    expected = [
        "| Latitude | Grid IDs | Shared fraction, pp | Independently varying fractions, pp |",
        "| --- | --- | --- | --- |",
    ]

    def display(pair: tuple[float, float]) -> str:
        """Render signed bounds at reader precision."""
        return " to ".join(f"{x:+.3f}".replace("-", "−") for x in pair)

    for row in rows[2:]:
        band = f"{row['south_latitude']}–{row['north_latitude']}°N"
        if row["bounds"] is None:
            expected.append(f"| {band} | none | unavailable | unavailable |")
            continue
        ids = ", ".join(row["grid_ids"])
        shared = display(row["bounds"]["shared_fraction_pp"])
        variable = display(row["bounds"]["independent_fractions_pp"])
        expected.append(f"| {band} | {ids} | {shared} | {variable} |")
    assert lines == expected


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
    assert_reader_table(report, rows)


def test_reader_table_rejects_corruption_even_with_duplicate_elsewhere() -> None:
    """Reject missing, changed, and repeated rows in the Betula section."""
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
    header = "## Ambiguous Betula and tree-associated change\n"
    target = (
        "| 61–64°N | 1082, 1128, 1178, 1180 | +2.849 to +5.569 | −10.258 to +18.676 |"
    )
    assert_reader_table(report, rows)
    for replacement in ("", target.replace("+2.849", "+2.850"), target + "\n" + target):
        prefix, section = report.split(header, 1)
        modified = (
            prefix + target + "\n\n" + header + section.replace(target, replacement, 1)
        )
        with pytest.raises(AssertionError):
            assert_reader_table(modified, rows)
