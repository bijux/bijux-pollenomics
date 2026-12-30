"""Check regional corrections on the retained C0023 LOVE consumer case."""

from __future__ import annotations

from copy import deepcopy
import csv
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any
import warnings

import numpy as np
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.reconstruction import analytical
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import run_love


def _fraction(value: float) -> Fraction:
    return Fraction.from_float(float(value))


def _requests(
    cover: np.ndarray, local: np.ndarray, regional: np.ndarray, observed: np.ndarray
) -> list[dict[str, Any]]:
    if not (cover.shape == local.shape == regional.shape == observed.shape):
        raise ValueError("correction axes differ")
    local_terms = [
        _fraction(x) * _fraction(y) for x, y in zip(cover, local, strict=True)
    ]
    regional_terms = [
        _fraction(x) * _fraction(y) for x, y in zip(cover, regional, strict=True)
    ]
    if any(value < 0 for value in local_terms + regional_terms):
        raise ValueError("negative correction term")
    denominator = sum(local_terms, Fraction())
    if denominator <= 0:
        raise ValueError("zero correction denominator")
    computed = float(np.sum(cover * local))
    if not np.isfinite(computed) or abs(_fraction(computed) - denominator) > Fraction(
        1, 10**15
    ):
        raise ValueError("denominator residual")
    scale = math.lcm(*(x.denominator for x in local_terms + regional_terms))
    terms = [int(value * scale) for value in local_terms]
    requests = []
    for numerator, actual in zip(regional_terms, observed, strict=True):
        exact = numerator / denominator
        if not np.isfinite(actual) or abs(_fraction(actual) - exact) > Fraction(
            1, 10**12
        ):
            raise ValueError("correction residual")
        requests.append(
            {
                "terms": terms,
                "numerator": int(numerator * scale),
                "denominator": sum(terms),
                "result": exact.numerator,
                "resultDen": exact.denominator,
            }
        )
    return requests


def _factor_request(
    taxa: list[str],
    cover: np.ndarray,
    local: np.ndarray,
    regional: np.ndarray,
    corrections: list[dict[str, Any]],
) -> dict[str, Any]:
    covers = [_fraction(value) for value in cover]
    local_factors = [_fraction(value) for value in local]
    regional_factors = [_fraction(value) for value in regional]
    cover_scale = math.lcm(*(value.denominator for value in covers))
    kernel_scale = math.lcm(
        *(value.denominator for value in local_factors + regional_factors)
    )
    factors = [
        {
            "id": taxon,
            "cover": int(value * cover_scale),
            "localKernel": int(a * kernel_scale),
            "regionalKernel": int(b * kernel_scale),
            "correctionNum": request["result"],
            "correctionDen": request["resultDen"],
        }
        for taxon, value, a, b, request in zip(
            taxa, covers, local_factors, regional_factors, corrections, strict=True
        )
    ]
    return {
        "source_panel": {
            "axis": taxa,
            "factors": factors,
            "denominator": sum(row["cover"] * row["localKernel"] for row in factors),
        }
    }


def test_retained_love_regional_corrections(monkeypatch: pytest.MonkeyPatch) -> None:
    regional_draws: list[np.ndarray] = []
    corrections: list[np.ndarray] = []
    outputs: list[np.ndarray] = []
    regional_owner = analytical._prepared_regional_cover
    love_owner = analytical._lov_arrays

    def capture_regional(*args: Any, **kwargs: Any) -> np.ndarray:
        value = regional_owner(*args, **kwargs)
        regional_draws.append(value.copy())
        return value

    def capture_love(*args: Any, **kwargs: Any) -> np.ndarray:
        corrections.append(np.asarray(args[4], dtype=float).copy())
        value = love_owner(*args, **kwargs)
        outputs.append(value.copy())
        return value

    monkeypatch.setattr(analytical, "_prepared_regional_cover", capture_regional)
    monkeypatch.setattr(analytical, "_lov_arrays", capture_love)
    local, regional, parameters, rings = load_love_example()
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
        result = run_love(local, regional, parameters["ppes"], rings, config)
    assert result.auxiliary["valid_ring"].tolist() == [False] * 7 + [True] * 3
    assert len(regional_draws) == 1 and len(corrections) == 3
    width = len(local.columns) - 1
    regional_k = result.auxiliary["Kreg"]
    local_k = result.auxiliary["Kloc"]
    assert (
        regional_k.columns.tolist()
        == local_k.columns.tolist()
        == local.columns[1:].tolist()
    )
    assert result.cover["mean"].index.equals(regional_k.index)
    trace = Path(
        "reports/science/analytical-love-ring-sensitivity/source-trace-cells.csv"
    )
    assert hashlib.sha256(trace.read_bytes()).hexdigest() == (
        "67ee3cc858b18b5b5c5383b7a99a683d397e8886b521bb4ae92458f0767747b6"
    )
    with trace.open(newline="", encoding="utf-8") as stream:
        rows = [row for row in csv.DictReader(stream) if row["scenario"] == "baseline"]
    assert len(rows) == 100
    assert all(bool(row["mean"]) == (int(row["ring"]) > 7) for row in rows)
    traced = {(int(row["ring"]), row["taxon"]): row["mean"] for row in rows}
    assert len(traced) == len(rows)
    requests = []
    factor_requests = []
    signed_requests = []
    for i in range(3):
        ring_regional = regional_k.iloc[i + 7].to_numpy(dtype=float)
        ring_local = local_k.iloc[i + 7].to_numpy(dtype=float)
        np.testing.assert_array_equal(result.cover["mean"].iloc[i + 7], outputs[i])
        ring_requests = _requests(
            regional_draws[0], ring_local, ring_regional, corrections[i]
        )
        requests.extend(ring_requests)
        factor_requests.append(
            _factor_request(
                local_k.columns.tolist(),
                regional_draws[0],
                ring_local,
                ring_regional,
                ring_requests,
            )
        )
        regional_exact = [
            Fraction(row["result"], row["resultDen"]) for row in ring_requests
        ]
        local_weight = [
            _fraction(count) / _fraction(ppe)
            for count, ppe in zip(
                local.iloc[0, 1:], parameters["ppes"]["ppe"], strict=True
            )
        ]
        q = [weight / sum(local_weight) for weight in local_weight]
        exact = [
            weight * (1 + sum(regional_exact)) - correction
            for weight, correction in zip(q, regional_exact, strict=True)
        ]
        assert sum(exact) == 1 and any(value < 0 for value in exact)
        weight_scale = math.lcm(*(value.denominator for value in local_weight))
        stored_weights = [int(value * weight_scale) for value in local_weight]
        total = sum(stored_weights)
        region_den = math.lcm(*(value.denominator for value in regional_exact))
        stored_corrections = [int(value * region_den) for value in regional_exact]
        signed_numerators = [value * total * region_den for value in exact]
        assert all(value.denominator == 1 for value in signed_numerators)
        signed_requests.append(
            {
                "source_signed_panel": {
                    "source": factor_requests[-1]["source_panel"],
                    "signed": {
                        "entries": [
                            {
                                "id": taxon,
                                "weight": weight,
                                "correction": correction,
                                "result": int(numerator),
                            }
                            for taxon, weight, correction, numerator in zip(
                                local_k.columns,
                                stored_weights,
                                stored_corrections,
                                signed_numerators,
                                strict=True,
                            )
                        ],
                        "total": total,
                        "regionSum": sum(stored_corrections),
                        "regionDen": region_den,
                    },
                }
            }
        )
        actual_correction = [_fraction(value) for value in corrections[i]]
        delta = [
            actual - expected
            for actual, expected in zip(actual_correction, regional_exact, strict=True)
        ]
        l1 = sum(abs(value) for value in delta)
        shifted = [
            weight * (1 + sum(actual_correction)) - correction
            for weight, correction in zip(q, actual_correction, strict=True)
        ]
        assert sum(abs(b - a) for a, b in zip(exact, shifted, strict=True)) <= 2 * l1
        for j, taxon in enumerate(local_k.columns):
            perturbation_bound = q[j] * l1 + abs(delta[j])
            assert shifted[j] - exact[j] == q[j] * sum(delta) - delta[j]
            assert abs(shifted[j] - exact[j]) <= perturbation_bound
            observed = _fraction(outputs[i][j])
            evaluation_error = abs(observed - shifted[j])
            assert evaluation_error + perturbation_bound < Fraction(1, 10**12)
            if exact[j] != 0:
                assert evaluation_error + perturbation_bound < abs(exact[j])
                assert (observed > 0) == (exact[j] > 0)
            assert abs(observed - Fraction(traced[i + 8, taxon])) < Fraction(3, 10**10)
        with pytest.raises(ValueError, match="correction residual"):
            _requests(
                regional_draws[0], ring_local, ring_regional, np.roll(corrections[i], 1)
            )
        with pytest.raises(ValueError, match="correction residual"):
            _requests(
                regional_draws[0], np.roll(ring_local, 1), ring_regional, corrections[i]
            )
        with pytest.raises(ValueError, match="correction residual"):
            _requests(
                regional_draws[0], ring_local, np.roll(ring_regional, 1), corrections[i]
            )
        with pytest.raises(ValueError, match="correction residual"):
            _requests(
                np.roll(regional_draws[0], 1), ring_local, ring_regional, corrections[i]
            )
        with pytest.raises(ValueError, match="zero correction denominator"):
            _requests(regional_draws[0], np.zeros(width), ring_regional, corrections[i])
    assert len(requests) == 30
    checker = os.environ.get("BIJUX_LRA_REGIONAL_CORRECTION_CHECKER")
    if os.environ.get("BIJUX_LRA_REQUIRE_REGIONAL_CORRECTION") == "1" and not checker:
        pytest.fail("Regional correction checker is required")
    if checker:

        def invoke(request: dict[str, Any]) -> tuple[int, bytes]:
            completed = subprocess.run(
                [str(Path(checker))],
                input=json.dumps(request).encode(),
                capture_output=True,
                timeout=15,
                check=False,
            )
            return completed.returncode, completed.stdout

        for request in requests:
            assert invoke(request) == (0, b"accepted\n")
        for request in factor_requests:
            assert invoke(request) == (0, b"accepted\n")
        for request in signed_requests:
            assert invoke(request) == (0, b"accepted\n")
        linked = signed_requests[0]
        for damage in ("order", "correction", "signed_result"):
            substituted = deepcopy(linked)
            signed = substituted["source_signed_panel"]["signed"]
            rows = signed["entries"]
            if damage == "order":
                rows.reverse()
            elif damage == "correction":
                rows[0]["correction"] += 1
                rows[1]["correction"] -= 1
                rows[0]["result"] -= signed["total"]
                rows[1]["result"] += signed["total"]
            else:
                rows[0]["result"] += 1
                rows[1]["result"] -= 1
            assert invoke(substituted) == (1, b"rejected\n")
        for damage in ("axis", "missing", "local", "regional"):
            changed_factor = deepcopy(factor_requests[0])
            panel = changed_factor["source_panel"]
            if damage == "axis":
                panel["axis"] = panel["axis"][1:] + panel["axis"][:1]
            elif damage == "missing":
                panel["factors"].pop()
            elif damage == "local":
                value = next(row for row in panel["factors"] if row["cover"] > 0)
                value["localKernel"] = 0
            else:
                value = next(row for row in panel["factors"] if row["cover"] > 0)
                value["regionalKernel"] += 1
            assert invoke(changed_factor) == (1, b"rejected\n")
        first = requests[0]
        for changed in (
            {**first, "denominator": 0},
            {**first, "numerator": first["numerator"] + 1},
            {**first, "terms": first["terms"][1:]},
            {**first, "resultDen": 0},
        ):
            assert invoke(changed) == (1, b"rejected\n")


def test_subnormal_kernel_refuses_underflowed_denominator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.models.errors import ValidationError

    local, regional, parameters, rings = load_love_example()
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=1, stochastic=False
    )
    monkeypatch.setattr(analytical, "DispersalFactorK", lambda *_args: 5e-324)
    with pytest.raises(
        ValidationError, match="correction denominator is zero or undefined"
    ):
        run_love(local, regional, parameters["ppes"], rings, config)


def test_conditional_taxon_restriction_rescales_local_and_regional_terms() -> None:
    local = (Fraction(1, 2), Fraction(1, 4), Fraction(1, 4))
    regional = (Fraction(1, 10), Fraction(3, 10), Fraction(1, 10))
    retained = (0, 1)

    def close(values: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
        total = sum(values)
        if total <= 0:
            raise ValueError("Positive retained local mass required")
        return tuple(value / total for value in values)

    def mix(p: tuple[Fraction, ...], r: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
        assert sum(p) == 1 and all(value >= 0 for value in (*p, *r))
        return close(tuple(a + b for a, b in zip(p, r, strict=True)))

    full = mix(local, regional)
    retained_local = tuple(local[i] for i in retained)
    retained_regional = tuple(regional[i] for i in retained)
    conditioned = close(tuple(full[i] for i in retained))
    reduced_local = close(retained_local)
    reduced_regional = tuple(value / sum(retained_local) for value in retained_regional)
    assert mix(reduced_local, reduced_regional) == conditioned
    assert mix(reduced_local, retained_regional) != conditioned

    with pytest.raises(ValueError, match="Positive retained local mass"):
        close((Fraction(0), Fraction(0)))
