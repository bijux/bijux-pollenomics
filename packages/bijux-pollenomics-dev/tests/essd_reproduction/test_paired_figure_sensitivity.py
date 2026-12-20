"""Check exact paired bounds and the retained figure account boundary."""

from fractions import Fraction
from itertools import product
from pathlib import Path

import pytest

from bijux_pollenomics_dev.essd_reproduction.paired_figure_sensitivity import (
    Interval,
    PairedBounds,
    Witness,
    aggregate_bounds,
    paired_bounds,
    retained_bounds,
)


def _interval(lo: int, hi: int) -> Interval:
    return Interval(Fraction(lo), Fraction(hi))


def test_shared_observation_and_ties_are_not_independent_errors() -> None:
    """Identical predictions have equal errors for every shared observation."""
    result = paired_bounds(_interval(0, 100), _interval(50, 50), _interval(50, 50))
    assert result.lower.difference == result.upper.difference == 0
    endpoint = paired_bounds(_interval(0, 100), _interval(0, 0), _interval(100, 100))
    assert endpoint.lower.difference == -100
    assert endpoint.upper.difference == 100
    assert endpoint.lower.observation == 0
    assert endpoint.upper.observation == 100


def test_small_closed_intervals_match_independent_grid_enumeration() -> None:
    """Check both bounds and their witnesses against all half-grid triples."""
    intervals = [_interval(a, b) for a in range(3) for b in range(a, 3)]
    grid = [Fraction(i, 2) for i in range(5)]
    for observed, first, second in product(intervals, repeat=3):
        result = paired_bounds(observed, first, second)
        possibilities = [
            abs(a - o) - abs(b - o)
            for o, a, b in product(grid, repeat=3)
            if observed.lo <= o <= observed.hi
            and first.lo <= a <= first.hi
            and second.lo <= b <= second.hi
        ]
        assert result.lower.difference == min(possibilities)
        assert result.upper.difference == max(possibilities)
        for witness in (result.lower, result.upper):
            assert observed.lo <= witness.observation <= observed.hi
            assert first.lo <= witness.first <= first.hi
            assert second.lo <= witness.second <= second.hi
            assert witness.difference == abs(witness.first - witness.observation) - abs(
                witness.second - witness.observation
            )


def test_omitted_label_model_has_attaining_bounds_and_refuses_invalid_counts() -> None:
    """One unrestricted omitted label can attain either signed extreme."""
    result = paired_bounds(_interval(50, 50), _interval(50, 50), _interval(50, 50))
    row = (_interval(50, 50), _interval(50, 50), _interval(50, 50))
    assert aggregate_bounds([row], 0) == (Fraction(), Fraction())
    assert aggregate_bounds([row], 1) == (Fraction(-50), Fraction(50))
    assert abs(Fraction(0) - 0) - abs(Fraction(100) - 0) == -100
    assert abs(Fraction(100) - 0) - abs(Fraction(0) - 0) == 100
    for invalid in (-1, True, 1.5):
        with pytest.raises(ValueError):
            aggregate_bounds([row], invalid)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        aggregate_bounds([], 0)
    with pytest.raises(ValueError):
        Interval(Fraction(2), Fraction(1))
    with pytest.raises(ValueError):
        Witness(Fraction(1), Fraction(1), Fraction(2), Fraction(0))
    with pytest.raises(ValueError):
        PairedBounds(result.upper, endpoint_witness(-1))


def endpoint_witness(difference: int) -> Witness:
    """Make one valid signed endpoint witness for admission controls."""
    if difference == -1:
        return Witness(Fraction(0), Fraction(0), Fraction(1), Fraction(-1))
    raise ValueError("unsupported test endpoint")


@pytest.mark.parametrize("changed", ["printed-labels.csv", "report.json"])
def test_retained_account_and_changed_bytes(tmp_path: Path, changed: str) -> None:
    """Bind actual retained rows without publishing source-derived results."""
    root = Path(__file__).resolve().parents[4]
    source = Path("reports/science/vegetation-reference/southern-sweden-figure")
    bounds = retained_bounds(root)
    with_omitted = retained_bounds(root, omitted=1)
    if not (
        -100 <= bounds[0] <= bounds[1] <= 100
        and -100 <= with_omitted[0] <= with_omitted[1] <= 100
    ):
        pytest.fail("Retained paired bounds are inconsistent", pytrace=False)
    destination = tmp_path / source
    destination.mkdir(parents=True)
    for name in ("printed-labels.csv", "report.json"):
        (destination / name).write_bytes((root / source / name).read_bytes())
    (destination / changed).write_bytes((destination / changed).read_bytes() + b"\n")
    with pytest.raises(ValueError, match="pinned bytes"):
        retained_bounds(tmp_path)
