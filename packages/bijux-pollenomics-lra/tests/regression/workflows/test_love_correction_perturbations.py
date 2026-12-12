"""Check hypothetical correction perturbations against signed LOVE."""

from __future__ import annotations

import csv
from fractions import Fraction
import hashlib
from pathlib import Path
from typing import Any, cast
import warnings

import numpy as np
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.reconstruction import analytical
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import run_love

F = Fraction
Row = tuple[str, Fraction, Fraction, Fraction, Fraction]
ROOT = Path(__file__).resolve().parents[5]
RESOURCE = (
    ROOT / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/resources/data"
)
PINS = {
    "LOVEexamplePollen.json": "40e94bd1b261097ba6417054975f60a6d525b239cf3604079030e0929f0e0fcc",
    "LOVEexampleParams.json": "34e861280b7a6ee4bc2d938f2f7c891ea057c44cdc3bfd60e5c27eadca915430",
    "LOVEexampleRings.json": "bd574247e704e446dd2d3d70895aeefeae6d6d9f067436e289692cf3a5048445",
}


def check_scenario(
    rows: list[Row], axis: list[str]
) -> tuple[list[Fraction], list[Fraction], list[Fraction]]:
    """Bound supplied perturbations of represented corrections on one named axis."""
    if not axis or len(set(axis)) != len(axis) or [row[0] for row in rows] != axis:
        raise ValueError("missing, duplicate or changed taxon axis")
    weights, corrections, changes, limits = (
        list(column) for column in zip(*(row[1:] for row in rows), strict=True)
    )
    if any(
        not isinstance(v, Fraction)
        for column in (weights, corrections, changes, limits)
        for v in column
    ):
        raise ValueError("finite rational inputs required")
    if any(q < 0 for q in weights) or sum(weights, F()) != 1:
        raise ValueError("weights must be a nonnegative closed vector")
    if any(e < 0 or abs(d) > e for d, e in zip(changes, limits, strict=True)):
        raise ValueError("perturbation outside supplied limits")
    total_change = sum(changes, F())
    total_limit = sum(limits, F())
    baseline = [
        q * (1 + sum(corrections, F())) - r
        for q, r in zip(weights, corrections, strict=True)
    ]
    delta = [q * total_change - d for q, d in zip(weights, changes, strict=True)]
    bounds = [
        (1 - q) * e + q * (total_limit - e)
        for q, e in zip(weights, limits, strict=True)
    ]
    return baseline, delta, bounds


def test_exact_bounds_signs_and_adverse_inputs() -> None:
    rows: list[Row] = [
        ("a", F(1, 4), F(2), F(1, 10), F(1, 10)),
        ("b", F(3, 4), F(0), F(-1, 10), F(1, 10)),
    ]
    baseline, delta, bounds = check_scenario(rows, ["a", "b"])
    assert baseline == [F(-5, 4), F(9, 4)]
    assert delta == [F(-1, 10), F(1, 10)]
    assert bounds == [F(1, 10), F(1, 10)]
    assert sum(map(abs, delta), F()) == sum(bounds, F()) == F(1, 5)
    for value, shift, limit in zip(baseline, delta, bounds, strict=True):
        assert abs(shift) <= limit and (value > 0) == (value + shift > 0)
    edge: list[Row] = [("a", F(0), F(0), F(1), F(1)), ("b", F(1), F(0), F(0), F(0))]
    assert check_scenario(edge, ["a", "b"])[1:] == ([F(-1), F(1)], [F(1), F(1)])
    near: list[Row] = [
        ("a", F(1, 2), F(0), F(1), F(1)),
        ("b", F(1, 2), F(0), F(-1), F(1)),
    ]
    s, d, e = check_scenario(near, ["a", "b"])
    assert s[0] > 0 and s[0] + d[0] < 0 and abs(s[0]) <= e[0]
    zero = [("a", F(1, 2), F(1), F(0), F(0)), ("b", F(1, 2), F(0), F(0), F(0))]
    assert check_scenario(zero, ["a", "b"]) == (
        [F(0), F(1)],
        [F(0), F(0)],
        [F(0), F(0)],
    )
    with pytest.raises(ValueError, match="taxon axis"):
        check_scenario(list(reversed(rows)), ["a", "b"])
    with pytest.raises(ValueError, match="taxon axis"):
        check_scenario(rows[:-1], ["a", "b"])
    invalid: list[list[Row]] = [
        [],
        rows + rows[:1],
        [("a", F(-1), F(), F(), F())],
        [("a", F(1), F(), F(1), F(-1))],
        [("a", F(1), F(), F(2), F(1))],
        [("a", F(1), F(), cast(Fraction, float("nan")), F(1))],
    ]
    for bad in invalid:
        with pytest.raises(ValueError):
            check_scenario(bad, [row[0] for row in bad])


def test_retained_rings_exercise_signed_consumer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert {
        name: hashlib.sha256((RESOURCE / name).read_bytes()).hexdigest()
        for name in PINS
    } == PINS
    trace = (
        ROOT / "reports/science/analytical-love-ring-sensitivity/source-trace-cells.csv"
    )
    assert (
        hashlib.sha256(trace.read_bytes()).hexdigest()
        == "67ee3cc858b18b5b5c5383b7a99a683d397e8886b521bb4ae92458f0767747b6"
    )
    assert (
        Path(analytical.__file__).resolve()
        == (
            ROOT
            / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/analytical.py"
        ).resolve()
    )
    with trace.open(newline="", encoding="utf-8") as stream:
        source_rows = [
            row for row in csv.DictReader(stream) if row["scenario"] == "baseline"
        ]
    source_values = {
        (int(row["ring"]), row["taxon"]): row["mean"] for row in source_rows
    }
    assert len(source_rows) == len(source_values) == 100
    local, regional, parameters, rings = load_love_example()
    names = local.columns[1:].tolist()
    assert len(names) == len(set(names)) == 10
    assert (
        regional.columns[1:].tolist() == parameters["ppes"]["Taxon"].tolist() == names
    )
    owner = analytical._lov_arrays
    regional_owner = analytical._prepared_regional_cover
    regional_covers: list[np.ndarray] = []
    observed: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []

    def capture_regional(*args: Any, **kwargs: Any) -> np.ndarray:
        value = regional_owner(*args, **kwargs)
        regional_covers.append(value.copy())
        return value

    def capture(*args: Any, **kwargs: Any) -> np.ndarray:
        assert args[3] is False and kwargs["alpha"] is None and kwargs["counts"] is None
        value = owner(*args, **kwargs)
        observed.append(
            (
                np.array(args[0], copy=True),
                np.array(args[1], copy=True),
                np.array(args[4], copy=True),
            )
        )
        return value

    monkeypatch.setattr(analytical, "_lov_arrays", capture)
    monkeypatch.setattr(analytical, "_prepared_regional_cover", capture_regional)
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=1,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        output = run_love(local, regional, parameters["ppes"], rings, config)
    assert output.auxiliary["valid_ring"].tolist() == [False] * 7 + [True] * 3
    assert (
        output.auxiliary["Kloc"].columns.tolist()
        == output.auxiliary["Kreg"].columns.tolist()
        == names
    )
    assert len(observed) == 3 and len(regional_covers) == 1
    for ring, (counts, ppe, corrections) in enumerate(observed, start=7):
        expected_correction = regional_covers[0] * output.auxiliary["Kreg"].iloc[
            ring
        ].to_numpy(dtype=float)
        expected_correction /= np.sum(
            regional_covers[0]
            * output.auxiliary["Kloc"].iloc[ring].to_numpy(dtype=float)
        )
        np.testing.assert_allclose(corrections, expected_correction, rtol=0, atol=1e-12)
        with pytest.raises(AssertionError):
            np.testing.assert_allclose(
                np.roll(corrections, 1), expected_correction, rtol=0, atol=1e-12
            )
        np.testing.assert_array_equal(counts, local.iloc[0, 1:].to_numpy(dtype=float))
        np.testing.assert_array_equal(
            ppe, parameters["ppes"]["ppe"].to_numpy(dtype=float)
        )
        weights = [
            F.from_float(float(x)) / F.from_float(float(y))
            for x, y in zip(counts, ppe, strict=True)
        ]
        weights = [w / sum(weights, F()) for w in weights]
        changed = corrections + np.array(
            [(-1 if i % 2 else 1) / 1024 for i in range(10)]
        )
        represented = [F.from_float(float(x)) for x in corrections]
        changes = [
            F.from_float(float(x)) - r
            for x, r in zip(changed, represented, strict=True)
        ]
        rows = [
            (name, q, r, d, F(1, 512))
            for name, q, r, d in zip(names, weights, represented, changes, strict=True)
        ]
        baseline, delta, bounds = check_scenario(rows, names)
        changed_exact = [
            q * (1 + sum((r + d for _, _, r, d, _ in rows), F())) - (r + d)
            for _, q, r, d, _ in rows
        ]
        assert changed_exact == [s + d for s, d in zip(baseline, delta, strict=True)]
        perturbed = owner(
            counts,
            ppe,
            np.zeros(10),
            False,
            changed,
            np.random.default_rng(0),
            alpha=None,
            counts=None,
        )
        original = output.cover["mean"].iloc[ring].to_numpy(dtype=float)
        assert all(
            abs(F.from_float(float(value)) - F(source_values[(ring + 1, name)]))
            < F(1, 10**10)
            for name, value in zip(names, original, strict=True)
        )
        for a, b, s, d, e in zip(
            original, perturbed, baseline, delta, bounds, strict=True
        ):
            assert abs(d) <= e
            assert abs(F.from_float(float(a)) - s) < F(1, 10**10)
            assert abs(F.from_float(float(b)) - (s + d)) < F(1, 10**10)
            if abs(s) > e:
                assert (s > 0) == (s + d > 0)
        assert (
            sum(map(abs, delta), F())
            <= sum(bounds, F())
            <= 2 * sum((row[4] for row in rows), F())
        )
        assert sum(bounds, F()) == F(18, 512)
    assert {
        name: hashlib.sha256((RESOURCE / name).read_bytes()).hexdigest()
        for name in PINS
    } == PINS
    assert (
        hashlib.sha256(trace.read_bytes()).hexdigest()
        == "67ee3cc858b18b5b5c5383b7a99a683d397e8886b521bb4ae92458f0767747b6"
    )
