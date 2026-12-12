"""Independent exact-rational checks of the two modeled cereal estimands."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.aggregation import cell_area_km2
from bijux_pollenomics_dev.landscape_history.landclim.cereal_share import (
    report,
    summarize,
)
from bijux_pollenomics_dev.landscape_history.landclim.indicators.inputs import BASE_CSV
from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
    SOURCE_PATHS,
    load_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
    PREDECESSOR_RECEIPT,
)


def exact(value: float) -> Fraction:
    return Fraction(*value.as_integer_ratio())


def witness(
    rows: list[tuple[float, float, float]],
) -> tuple[Fraction, Fraction, Fraction] | None:
    """Return total ratio, area mean and area covariance over positive OL."""
    admitted = [(exact(w), exact(ol), exact(al)) for w, ol, al in rows if ol > 0]
    if not admitted:
        return None
    assert all(w > 0 and 0 <= al <= ol for w, ol, al in admitted)
    area = sum((w for w, _, _ in admitted), Fraction())
    open_sum = sum((w * ol for w, ol, _ in admitted), Fraction())
    cereal_sum = sum((w * al for w, _, al in admitted), Fraction())
    area_mean = sum((w * al / ol for w, ol, al in admitted), Fraction()) / area
    open_weighted = sum(
        (w * ol / open_sum * (al / ol) for w, ol, al in admitted), Fraction()
    )
    ratio = cereal_sum / open_sum
    assert ratio == open_weighted
    mean_open = open_sum / area
    covariance = (
        sum(
            (w * (ol - mean_open) * (al / ol - area_mean) for w, ol, al in admitted),
            Fraction(),
        )
        / area
    )
    assert ratio - area_mean == covariance / mean_open
    assert 0 <= ratio <= 1 and 0 <= area_mean <= 1
    return ratio, area_mean, covariance


def test_unequal_weights_and_swapped_denominator() -> None:
    rows = [(2.0, 20.0, 10.0), (1.0, 10.0, 8.0)]
    result = witness(rows)
    assert result is not None
    ratio, mean, covariance = result
    assert ratio == Fraction(14, 25) and mean == Fraction(3, 5)
    assert covariance < 0
    actual = summarize(rows)
    assert actual["ratio_of_weighted_covers_percent"] == float(100 * ratio)
    assert actual["weighted_mean_cell_ratio_percent"] == float(100 * mean)
    wrong_denominator = Fraction(2 * 10 + 8, 2 + 1)
    assert wrong_denominator != ratio
    assert wrong_denominator != mean

    def check_emitted(total_ratio_percent: float, mean_percent: float) -> None:
        if (total_ratio_percent, mean_percent) != (
            float(100 * ratio),
            float(100 * mean),
        ):
            raise ValueError(
                "reported cereal estimands disagree with their denominators"
            )

    check_emitted(
        actual["ratio_of_weighted_covers_percent"],
        actual["weighted_mean_cell_ratio_percent"],
    )
    with pytest.raises(ValueError, match="denominators"):
        check_emitted(float(100 * wrong_denominator), float(100 * mean))
    with pytest.raises(ValueError, match="denominators"):
        check_emitted(float(100 * mean), float(100 * ratio))


def test_constant_ratios_zero_open_and_empty() -> None:
    rows = [(2.0, 20.0, 10.0), (1.0, 10.0, 5.0), (7.0, 0.0, 0.0)]
    result = witness(rows)
    assert result == (Fraction(1, 2), Fraction(1, 2), Fraction(0))
    actual = summarize(rows)
    assert actual["ratio_of_weighted_covers_percent"] == 50
    assert actual["weighted_mean_cell_ratio_percent"] == 50
    assert actual["zero_denominator_area_km2"] == 7
    assert witness([]) is None and witness([(1.0, 0.0, 0.0)]) is None
    assert summarize([])["ratio_of_weighted_covers_percent"] is None
    assert summarize([(1.0, 0.0, 0.0)])["weighted_mean_cell_ratio_percent"] is None


def test_percentage_points_are_not_relative_percent_change() -> None:
    before, after = Fraction(1, 10), Fraction(3, 50)
    assert 100 * (after - before) == -4
    assert 100 * (after - before) / before == -40


def test_retained_southern_cohorts_bind_estimands_and_covariance() -> None:
    default = Path(__file__).resolve().parents[5]
    repository = Path(os.environ.get("BIJUX_LANDCLIM_REPOSITORY", str(default)))
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT, BASE_CSV)
    if not all((repository / name).is_file() for name in paths):
        pytest.skip("complete retained LandClim source checkout required")

    def pins() -> dict[str, str]:
        return {
            name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
            for name in paths
        }

    before = pins()
    output = report(repository)
    cells = load_cells(repository)
    index = {(cell.grid_id, cell.younger_bp, cell.older_bp): cell for cell in cells}
    assert len(index) == len(cells)
    methods = (
        Path(__file__).resolve().parents[5]
        / "reports/science/swedish-landscape-history/methods.md"
    ).read_text()
    expected_ids = ["779", "829", "830", "831", "832", "878", "880", "882"]
    estimates = []
    for window, bounds, expected in (
        ("100-350 BP", (100, 350), (9.9657, 9.7019)),
        ("0-100 BP", (0, 100), (5.9466, 6.4292)),
    ):
        row = next(
            row for row in output if row["band_index"] == 0 and row["window"] == window
        )
        assert row["grid_ids"] == expected_ids and row["excluded_grid_ids"] == []
        selected = [index[grid, *bounds] for grid in expected_ids]
        assert all(
            cell.status == "eligible" and cell.estimates["OL"] > 0 for cell in selected
        )
        inputs = [
            (cell_area_km2(cell.latitude), cell.estimates["OL"], cell.estimates["AL"])
            for cell in selected
        ]
        result = witness(inputs)
        assert result is not None
        ratio, mean, covariance = result
        assert row["ratio_of_weighted_covers_percent"] == float(100 * ratio)
        assert row["weighted_mean_cell_ratio_percent"] == float(100 * mean)
        assert round(float(100 * ratio), 4) == expected[0]
        assert round(float(100 * mean), 4) == expected[1]
        assert (
            f"| 55–58°N | {window} | 8 | {float(100 * ratio):.4f} | "
            f"{float(100 * mean):.4f} | 0.0 | 0.0 |"
        ) in methods
        estimates.append((ratio, mean, covariance))
    assert estimates[0][2] > 0 and estimates[1][2] < 0
    assert float(100 * (estimates[1][0] - estimates[0][0])) == pytest.approx(
        -4.019076903919083
    )
    assert float(100 * (estimates[1][1] - estimates[0][1])) == pytest.approx(
        -3.272734888251029
    )
    assert before == pins()
