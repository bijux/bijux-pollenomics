"""Check conditional Betula extrema against exact represented-input vertices."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
import hashlib
from itertools import product
from math import fsum, inf, nextafter
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.aggregation import cell_area_km2
from bijux_pollenomics_dev.landscape_history.landclim.classification import GROUPS
from bijux_pollenomics_dev.landscape_history.landclim.forest_bounds import (
    bound_changes,
    summarize_bounds,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
    SOURCE_PATHS,
    WINDOWS,
    load_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
    PREDECESSOR_RECEIPT,
    reconcile_published_cells,
)

Row = tuple[str, Fraction, Fraction, Fraction, Fraction, Fraction]


def require_source_rows(source: list[Row], supplied: list[Row]) -> None:
    """Bind each ordered witness component to the selected source cohort."""
    if supplied != source:
        raise ValueError("witness source components differ")


def scenario(
    rows: list[Row], before: tuple[Fraction, ...], after: tuple[Fraction, ...]
) -> Fraction:
    """Evaluate a declared, bounded assignment on an identified cohort."""
    if not rows or len(before) != len(rows) or len(after) != len(rows):
        raise ValueError("cohort or fraction axis differs")
    if len({row[0] for row in rows}) != len(rows):
        raise ValueError("duplicate cohort identity")
    if any(not 0 <= value <= 1 for value in (*before, *after)):
        raise ValueError("classification fractions must be in [0, 1]")
    if any(
        w <= 0 or b < 0 or a < 0 or bb < 0 or ba < 0 or b + bb > 100 or a + ba > 100
        for _, w, b, a, bb, ba in rows
    ):
        raise ValueError("invalid modeled cover or area")
    total = sum((w for _, w, *_ in rows), Fraction())
    return (
        sum(
            (
                w * (a - b + y * ba - x * bb)
                for (_, w, b, a, bb, ba), x, y in zip(rows, before, after, strict=True)
            ),
            Fraction(),
        )
        / total
    )


def endpoints(
    rows: list[Row],
) -> tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]:
    """Enumerate the two boxes' vertices, without claiming a general proof."""
    axes = list(product((Fraction(0), Fraction(1)), repeat=len(rows)))
    shared = [scenario(rows, axis, axis) for axis in axes]
    independent = [scenario(rows, old, new) for old in axes for new in axes]
    return (min(shared), max(shared)), (min(independent), max(independent))


def exact(value: float) -> Fraction:
    return Fraction(*value.as_integer_ratio())


def test_scenario_refuses_invalid_constraints_and_changed_source() -> None:
    rows: list[Row] = [
        ("a", Fraction(1), Fraction(30), Fraction(31), Fraction(5), Fraction(6)),
        ("b", Fraction(2), Fraction(20), Fraction(19), Fraction(3), Fraction(2)),
    ]
    zeros = (Fraction(0), Fraction(0))
    with pytest.raises(ValueError, match="fractions"):
        scenario(rows, (Fraction(-1, 10), Fraction(0)), zeros)
    with pytest.raises(ValueError, match="fractions"):
        scenario(rows, zeros, (Fraction(0), Fraction(11, 10)))
    with pytest.raises(ValueError, match="axis"):
        scenario(rows, zeros[:1], zeros)
    with pytest.raises(ValueError, match="duplicate"):
        scenario([rows[0], rows[0]], zeros, zeros)
    shared, independent = endpoints(rows)
    assert independent[0] <= shared[0] <= shared[1] <= independent[1]
    fractional = (Fraction(1, 3), Fraction(2, 3))
    value = scenario(rows, fractional, fractional)
    assert shared[0] <= value <= shared[1]
    changed = list(rows)
    changed[0] = (
        "a",
        Fraction(1),
        Fraction(31),
        Fraction(31),
        Fraction(5),
        Fraction(6),
    )
    with pytest.raises(ValueError, match="source components"):
        require_source_rows(rows, changed)
    assert endpoints(changed) != (shared, independent)


def test_retained_cohort_vertices_and_conditional_sign() -> None:
    root = Path(
        os.environ.get(
            "BIJUX_LANDCLIM_REPOSITORY", str(Path(__file__).resolve().parents[5])
        )
    )
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)
    if not all((root / name).is_file() for name in paths):
        pytest.skip("complete retained LandClim source checkout required")

    def pins() -> dict[str, str]:
        return {
            name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in paths
        }

    prior = pins()
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    summaries = summarize_bounds(cells, WINDOWS[1], WINDOWS[0])
    row = next(
        value
        for value in summaries
        if value["south_latitude"] == 61 and value["north_latitude"] == 64
    )
    assert row["grid_ids"] == ["1082", "1128", "1178", "1180"]
    lookup = {(cell.grid_id, cell.younger_bp, cell.older_bp): cell for cell in cells}
    assert len(lookup) == len(cells)
    taxa = [
        taxon
        for group in ("conifers", "broadleaved_trees")
        for taxon in GROUPS[group]
        if taxon != "Betula"
    ]
    rows: list[Row] = []
    float_inputs = []
    for name in row["grid_ids"]:
        before = lookup[name, *WINDOWS[1]]
        after = lookup[name, *WINDOWS[0]]
        assert (
            before.status == after.status == "eligible"
            and before.latitude == after.latitude
        )
        values = (
            cell_area_km2(before.latitude),
            fsum(before.estimates[t] for t in taxa),
            fsum(after.estimates[t] for t in taxa),
            before.estimates["Betula"],
            after.estimates["Betula"],
        )
        float_inputs.append(values)
        w, b, a, bb, ba = (exact(value) for value in values)
        rows.append((name, w, b, a, bb, ba))
    require_source_rows(rows, list(rows))
    changed = list(rows)
    name, w, b, a, bb, ba = changed[0]
    changed[0] = (name, w, b, a, bb + Fraction(1, 1000), ba)
    with pytest.raises(ValueError, match="source components"):
        require_source_rows(rows, changed)
    shared, independent = endpoints(rows)
    assert independent[0] <= shared[0] <= shared[1] <= independent[1]
    assert shared[0] > 0 and independent[0] < 0 < independent[1]
    assert Fraction(Decimal("2.848")) <= shared[0] < Fraction(Decimal("2.849"))
    assert Fraction(Decimal("5.569")) < shared[1] <= Fraction(Decimal("5.570"))
    consumer = bound_changes(float_inputs)
    assert row["bounds"] == consumer
    for exact_pair, (lower, upper) in (
        (shared, consumer["shared_fraction_pp"]),
        (independent, consumer["independent_fractions_pp"]),
    ):
        assert exact(lower) <= exact_pair[0] <= exact_pair[1] <= exact(upper)
        assert exact(nextafter(lower, inf)) > exact_pair[0]
        assert exact(nextafter(upper, -inf)) < exact_pair[1]
    methods = (
        Path(__file__).resolve().parents[5]
        / "reports/science/swedish-landscape-history/methods.md"
    ).read_text()

    def display(pair: tuple[float, float]) -> str:
        return " to ".join(f"{value:+.3f}".replace("-", "−") for value in pair)

    table_row = (
        "| 61–64°N | 1082, 1128, 1178, 1180 | "
        f"{display(consumer['shared_fraction_pp'])} | "
        f"{display(consumer['independent_fractions_pp'])} |"
    )
    assert (
        table_row
        == "| 61–64°N | 1082, 1128, 1178, 1180 | +2.849 to +5.569 | −10.258 to +18.676 |"
    )
    assert table_row in methods
    missing = next(
        value
        for value in summaries
        if value["south_latitude"] == 64 and value["north_latitude"] == 67
    )
    assert missing["grid_ids"] == [] and missing["bounds"] is None
    assert prior == pins()
