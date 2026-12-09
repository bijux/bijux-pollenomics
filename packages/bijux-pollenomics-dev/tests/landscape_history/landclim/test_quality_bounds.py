"""High-quality subset bounds retain their all-eligible population."""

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
