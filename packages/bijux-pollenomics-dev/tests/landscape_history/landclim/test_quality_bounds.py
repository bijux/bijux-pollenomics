"""High-quality subset bounds retain their all-eligible population."""

from fractions import Fraction
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_dev.landscape_history.landclim.quality_bounds import (
    bound_quality,
)


def test_weighted_bounds_contain_full_cohort_and_high_mean_can_differ() -> None:
    """Unobserved low-quality cells span bounded nested covers."""
    result = bound_quality([(1.0, True, 40.0, 10.0), (3.0, False, 20.0, 5.0)])
    assert result["high_area_fraction"] == pytest.approx(0.25)
    assert result["OL"]["high_mean"] == pytest.approx(40)
    assert result["OL"]["all_mean"] == pytest.approx(25)
    assert result["OL"]["bounds"] == pytest.approx((10, 85))
    assert result["AL"]["all_mean"] == pytest.approx(6.25)
    assert result["AL"]["bounds"] == pytest.approx((2.5, 77.5))


def test_no_high_quality_retains_full_unknown_bounds() -> None:
    """No high support means no high mean and a full 0–100 interval."""
    result = bound_quality([(1.0, False, 40.0, 10.0)])
    assert result["OL"]["high_mean"] is None
    assert result["OL"]["bounds"] == (0, 100)


def test_small_low_quality_area_is_not_erased_from_upper_bound() -> None:
    result = bound_quality([(1e16, True, 0.0, 0.0), (1.0, False, 100.0, 100.0)])
    exact = Fraction(100, 10**16 + 1)
    for metric in ("OL", "AL"):
        lower, upper = result[metric]["bounds"]
        assert lower == 0
        assert Fraction(upper) >= exact
        assert result[metric]["all_mean"] > 0


def test_all_high_endpoint_encloses_unrepresentable_weighted_mean() -> None:
    rows = [(0.1, True, 0.1, 0.1), (0.2, True, 0.2, 0.2)]
    exact = sum(Fraction(w) * Fraction(ol) for w, _, ol, _ in rows) / sum(
        Fraction(w) for w, _, _, _ in rows
    )
    lower, upper = bound_quality(rows)["OL"]["bounds"]
    assert Fraction(lower) <= exact <= Fraction(upper)
    assert lower < upper


def test_nonzero_low_area_fraction_cannot_round_to_complete_high_support() -> None:
    with pytest.raises(
        ValueError, match="Low-quality area fraction is not representable"
    ):
        bound_quality([(1.0, True, 50.0, 25.0), (5e-324, False, 0.0, 0.0)])


@pytest.mark.parametrize("scalar", [np.float32, np.longdouble])
def test_numpy_scalar_bounds_enclose_their_exact_values(scalar: Any) -> None:
    rows = [
        (scalar("0.1"), True, scalar("0.7"), scalar("0.2")),
        (scalar("0.3"), False, scalar("0.4"), scalar("0.1")),
    ]
    a, b = rows

    def r(x: Any) -> Fraction:
        return Fraction(*x.as_integer_ratio())

    exact_low = r(a[0]) * r(a[2]) / (r(a[0]) + r(b[0]))
    exact_high = (r(a[0]) * r(a[2]) + 100 * r(b[0])) / (r(a[0]) + r(b[0]))
    low, high = bound_quality(rows)["OL"]["bounds"]
    assert Fraction(low) <= exact_low <= exact_high <= Fraction(high)


@pytest.mark.parametrize(
    "row", [(1.0, True, 30.0, 31.0), (0.0, True, 10.0, 5.0), (1.0, True, 101.0, 2.0)]
)
def test_invalid_area_or_nested_cover_refused(
    row: tuple[float, bool, float, float],
) -> None:
    """Do not apply joint-cover assumptions to incompatible inputs."""
    with pytest.raises(ValueError):
        bound_quality([row])


def test_source_bounds_contain_actual_means() -> None:
    """The deposited Swedish grid values lie within every marginal interval."""
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
        WINDOWS,
        load_cells,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.quality_bounds import (
        summarize_quality,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
        reconcile_published_cells,
    )

    root = Path.cwd()
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    for window in WINDOWS:
        for row in summarize_quality(cells, window):
            bounds = row["bounds"]
            if bounds is None:
                assert row["normalized_weights"] == {}
                continue
            assert sum(row["normalized_weights"].values()) == pytest.approx(1)
            assert set(row["normalized_weights"]) == set(row["eligible_grid_ids"])
            for metric in ("AL", "OL"):
                lower, upper = bounds[metric]["bounds"]
                assert lower - 1e-10 <= bounds[metric]["all_mean"] <= upper + 1e-10


def test_reader_table_matches_reconciled_source() -> None:
    """Every displayed bound and population is generated from the source."""
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells
    from bijux_pollenomics_dev.landscape_history.landclim.quality_bounds import (
        MetricBounds,
        summarize_quality,
    )

    root = Path.cwd()
    report = (
        Path(__file__).resolve().parents[5]
        / "reports/science/swedish-landscape-history/methods.md"
    ).read_text()
    section = report.split("## What high-quality support permits\n", 1)[1].split(
        "\n## ", 1
    )[0]
    rows = summarize_quality(load_cells(root), (0, 100))

    def display(item: MetricBounds) -> str:
        """Render one metric at the reader's precision."""
        high = (
            "unavailable" if item["high_mean"] is None else f"{item['high_mean']:.3f}"
        )
        lower, upper = item["bounds"]
        return f"{high}; {item['all_mean']:.3f}; {lower:.3f}–{upper:.3f}"

    expected = []
    for row in rows:
        bounds = row["bounds"]
        assert bounds is not None
        expected.append(
            f"| {row['south_latitude']}–{row['north_latitude']}°N | {len(row['high_grid_ids'])} / {len(row['eligible_grid_ids'])} | {row['excluded_area_km2']:.0f} | {display(bounds['OL'])} | {display(bounds['AL'])} |"
        )
    actual = [line for line in section.splitlines() if line.startswith("| ")][2:]
    assert actual == expected
