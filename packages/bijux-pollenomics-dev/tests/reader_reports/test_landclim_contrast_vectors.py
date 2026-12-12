"""Check source-keyed OL contrast terms and centered-vector moment bounds."""

from __future__ import annotations

import csv
from decimal import Decimal
from fractions import Fraction
import hashlib
import io
from pathlib import Path

import pytest

from bijux_pollenomics_dev.reader_reports import landclim_evidence as evidence

Key = tuple[str, str]
Term = tuple[Key, Fraction, str]


def keyed_terms(cells: bytes) -> list[Term]:
    """Independently bind each signed area coefficient to its source cell."""
    rows = list(csv.DictReader(io.StringIO(cells.decode("utf-8"))))
    index = {(row["window_bp1950"], row["grid_id"]): row for row in rows}
    expected = {
        (window, grid) for window in evidence.WINDOWS for grid in evidence.GRIDS
    }
    if len(rows) != 16 or len(index) != 16 or set(index) != expected:
        raise ValueError("source cohort keys differ")
    weights = [
        Fraction(index[(evidence.WINDOWS[0], grid)]["weight_km2"])
        for grid in evidence.GRIDS
    ]
    if any(weight <= 0 for weight in weights):
        raise ValueError("invalid area")
    for grid, weight in zip(evidence.GRIDS, weights, strict=True):
        if Fraction(index[(evidence.WINDOWS[1], grid)]["weight_km2"]) != weight:
            raise ValueError("paired area differs")
    total = sum(weights, Fraction())
    return [
        ((window, grid), sign * weight / total, index[(window, grid)]["OL_se"])
        for window, sign in ((evidence.WINDOWS[0], -1), (evidence.WINDOWS[1], 1))
        for grid, weight in zip(evidence.GRIDS, weights, strict=True)
    ]


def require_terms(expected: list[Term], supplied: list[Term]) -> None:
    """Refuse altered, repeated or omitted keyed coefficients and SE tokens."""
    keys = [term[0] for term in supplied]
    if len(keys) != len(set(keys)) or {key: (c, sd) for key, c, sd in supplied} != {
        key: (c, sd) for key, c, sd in expected
    }:
        raise ValueError("keyed contrast terms differ")


def centered(length: Fraction, orientation: int = 1) -> tuple[Fraction, ...]:
    """One centered Euclidean vector whose exact norm equals length."""
    half = length * orientation / 2
    return half, -half, half, -half


def squared_sum(vectors: list[tuple[Fraction, ...]]) -> Fraction:
    assert all(sum(vector, Fraction()) == 0 for vector in vectors)
    sums = [sum(coordinates, Fraction()) for coordinates in zip(*vectors, strict=True)]
    return sum((value * value for value in sums), Fraction())


def test_centered_alignment_cancellation_and_invalid_sd() -> None:
    bounds = evidence.marginal_sd_bounds
    terms = [(Fraction(1), "3"), (Fraction(-1), "2"), (Fraction(1), "1")]
    lower, upper = bounds(terms)
    assert (lower, upper) == (Fraction(0), Fraction(6))
    assert squared_sum([centered(Fraction(n)) for n in (3, 2, 1)]) == upper**2
    assert (
        squared_sum(
            [
                centered(Fraction(3)),
                centered(Fraction(2), -1),
                centered(Fraction(1), -1),
            ]
        )
        == lower**2
    )
    nonzero_lower, nonzero_upper = bounds([(Fraction(1), "3"), (Fraction(-1), "1")])
    assert (nonzero_lower, nonzero_upper) == (Fraction(2), Fraction(4))
    assert (
        squared_sum([centered(Fraction(3)), centered(Fraction(1), -1)])
        == nonzero_lower**2
    )
    for token in ("", "-1"):
        with pytest.raises(ValueError, match="standard error"):
            bounds([(Fraction(1), token)])
    with pytest.raises(ValueError, match="No standard error"):
        bounds([])
    assert evidence._outward_six(Fraction(1, 3), upper=False) == "0.333333"
    assert evidence._outward_six(Fraction(1, 3), upper=True) == "0.333334"
    assert evidence._outward_six(Fraction(1), upper=True) == "1.000000"


def test_source_keyed_coefficients_and_outward_bounds() -> None:
    study = (
        Path(__file__).resolve().parents[4]
        / "reports/science/swedish-landscape-history"
    )
    files = [
        study / "paired-source-cells.csv",
        study / "trajectories.csv",
        study / "figures/recent-trajectories.svg",
        study / "agricultural-indicators/trajectories.csv",
    ]
    captured = [path.read_bytes() for path in files]
    assert hashlib.sha256(captured[0]).hexdigest() == evidence.SOURCE_SHA
    result = evidence.verify_evidence(*captured)
    assert result["ol_contrast_sd_bounds_pp"] == ["0.000000", "28.418637"]
    terms = keyed_terms(captured[0])
    require_terms(terms, list(terms))
    assert (
        sum(
            (
                coefficient
                for (window, _), coefficient, _ in terms
                if window == evidence.WINDOWS[0]
            ),
            Fraction(),
        )
        == -1
    )
    assert (
        sum(
            (
                coefficient
                for (window, _), coefficient, _ in terms
                if window == evidence.WINDOWS[1]
            ),
            Fraction(),
        )
        == 1
    )
    lower, upper = evidence.marginal_sd_bounds(
        [(coefficient, sd) for _, coefficient, sd in terms]
    )
    assert lower == 0
    assert Fraction(Decimal("28.418636")) < upper <= Fraction(Decimal("28.418637"))
    lengths = [abs(coefficient) * Fraction(sd) for _, coefficient, sd in terms]
    assert all(length >= 0 for length in lengths)
    assert sum(lengths, Fraction()) == upper
    assert max(Fraction(0), *(2 * length - upper for length in lengths)) == lower
    assert squared_sum([centered(length) for length in lengths]) == upper**2
    assert all(Fraction(0) <= abs(length) <= upper for length in lengths)
    altered = list(terms)
    key, coefficient, sd = altered[0]
    altered[0] = key, coefficient + Fraction(1, 10**12), sd
    with pytest.raises(ValueError, match="keyed contrast"):
        require_terms(terms, altered)
    with pytest.raises(ValueError, match="keyed contrast"):
        require_terms(terms, terms[:-1])
    with pytest.raises(ValueError, match="keyed contrast"):
        require_terms(terms, terms[:-1] + terms[:1])
    assert [path.read_bytes() for path in files] == captured
