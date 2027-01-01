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


def test_exact_gram_contrast_preserves_signed_weights_and_marginals() -> None:
    terms = [(Fraction(1), "3"), (Fraction(-1), "2"), (Fraction(1), "1")]
    aligned: list[tuple[Fraction, ...]] = [
        (Fraction(3), Fraction(0)),
        (Fraction(2), Fraction(0)),
        (Fraction(1), Fraction(0)),
    ]
    assert evidence.gram_contrast_variance(terms, aligned) == Fraction(4)
    orthogonal: list[tuple[Fraction, ...]] = [
        (Fraction(3), Fraction(0)),
        (Fraction(0), Fraction(2)),
        (Fraction(1), Fraction(0)),
    ]
    assert evidence.gram_contrast_variance(terms, orthogonal) == Fraction(20)
    lower, upper = evidence.marginal_sd_bounds(terms)
    assert lower**2 <= Fraction(20) <= upper**2
    with pytest.raises(ValueError, match="factor norm"):
        evidence.gram_contrast_variance(
            terms, [(Fraction(4), Fraction(0)), *aligned[1:]]
        )
    with pytest.raises(ValueError, match="aligned"):
        evidence.gram_contrast_variance(terms, [aligned[0], (Fraction(2),), aligned[2]])


def test_source_keyed_coefficients_and_outward_bounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
    terms = keyed_terms(captured[0])
    expected = [(coefficient, sd) for _, coefficient, sd in terms]
    observed: list[list[tuple[Fraction, str]]] = []
    bounds = evidence.marginal_sd_bounds

    def capture_terms(values: list[tuple[Fraction, str]]) -> tuple[Fraction, Fraction]:
        observed.append(values.copy())
        return bounds(values)

    monkeypatch.setattr(evidence, "marginal_sd_bounds", capture_terms)
    result = evidence.verify_evidence(*captured)
    assert result["ol_contrast_sd_bounds_pp"] == ["0.000000", "28.418637"]
    assert observed == [expected]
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
    lower, upper = bounds(expected)
    assert lower == 0
    assert Fraction(Decimal("28.418636")) < upper <= Fraction(Decimal("28.418637"))
    lengths = [abs(coefficient) * Fraction(sd) for _, coefficient, sd in terms]
    assert all(length >= 0 for length in lengths)
    assert sum(lengths, Fraction()) == upper
    assert max(Fraction(0), *(2 * length - upper for length in lengths)) == lower
    assert squared_sum([centered(length) for length in lengths]) == upper**2
    assert all(Fraction(0) <= abs(length) <= upper for length in lengths)
    assert [path.read_bytes() for path in files] == captured


def test_verifier_refuses_altered_source_membership_and_weight(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    study = (
        Path(__file__).resolve().parents[4]
        / "reports/science/swedish-landscape-history"
    )
    paths = [
        study / "paired-source-cells.csv",
        study / "trajectories.csv",
        study / "figures/recent-trajectories.svg",
        study / "agricultural-indicators/trajectories.csv",
    ]
    captured = [path.read_bytes() for path in paths]
    reader = csv.DictReader(io.StringIO(captured[0].decode("utf-8")))
    rows = list(reader)
    assert reader.fieldnames is not None
    fieldnames = reader.fieldnames

    def serialize(changed: list[dict[str, str]]) -> bytes:
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(changed)
        return output.getvalue().encode("utf-8")

    altered = [row.copy() for row in rows]
    altered[0]["weight_km2"] = str(Decimal(altered[0]["weight_km2"]) + 1)
    cases = [
        (serialize(altered), "matched weights differ"),
        (serialize(rows[:-1]), "membership differs"),
        (serialize(rows[:-1] + rows[:1]), "membership differs"),
    ]
    for source, structural_error in cases:
        with monkeypatch.context() as scoped:
            with pytest.raises(ValueError, match="input identity differs"):
                evidence.verify_evidence(source, *captured[1:])
            # Isolate structural checks after the separate byte-identity guard.
            scoped.setattr(evidence, "SOURCE_SHA", hashlib.sha256(source).hexdigest())
            with pytest.raises(ValueError, match=structural_error):
                evidence.verify_evidence(source, *captured[1:])
    assert [path.read_bytes() for path in paths] == captured
