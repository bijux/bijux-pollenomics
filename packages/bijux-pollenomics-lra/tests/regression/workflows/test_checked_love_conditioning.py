"""Check signed LOVE conditioning against exact dyadic source draws."""

from __future__ import annotations

from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.reconstruction.composition import (
    LoveCoverDrawError,
    condition_love_cover,
)
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import local


def _check(executable: Path, request: object) -> bool:
    response = subprocess.run(
        [str(executable)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if (response.returncode, response.stdout) not in (
        (0, b"accepted\n"),
        (1, b"rejected\n"),
    ):
        pytest.fail("Conditioning checker returned an invalid response")
    return response.returncode == 0


def _exact(values: np.ndarray) -> tuple[dict[str, object], list[Fraction]]:
    """Represent each finite binary64 input in one exact integer scale."""
    fractions = [Fraction.from_float(float(value)) for value in values]
    denominator = math.lcm(*(value.denominator for value in fractions))
    raw = [value.numerator * (denominator // value.denominator) for value in fractions]
    clipped = [max(value, 0) for value in raw]
    total = sum(clipped)
    if total <= 0:
        raise ValueError("No positive conditioned mass")
    return {"raw": raw, "clipped": clipped, "total": total}, [
        Fraction(value, total) for value in clipped
    ]


def test_actual_love_retains_raw_draws_and_checks_conditioned_axis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = os.environ.get("BIJUX_LRA_CONDITIONING_CHECKER")
    if selected is None:
        pytest.skip("Compiled Lean checker was not selected")
    executable = Path(selected)
    captures: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []

    def observe(samples: np.ndarray, valid_rings: np.ndarray) -> Any:
        before = samples.copy()
        conditioned, status = condition_love_cover(samples, valid_rings)
        if not np.array_equal(samples, before, equal_nan=True):
            pytest.fail("LOVE conditioning changed raw signed draws")
        for draw, ring in np.argwhere(status == "valid"):
            request, expected = _exact(samples[draw, ring])
            if not _check(executable, request):
                pytest.fail("Exact conditioning checker rejected a source draw")
            actual = conditioned[draw, ring]
            if len(actual) != len(expected) or any(
                not np.isfinite(value)
                or abs(Fraction.from_float(float(value)) - exact) > Fraction(1, 10**12)
                for value, exact in zip(actual, expected, strict=True)
            ):
                pytest.fail("Conditioned taxon axis differs from exact closure")
        repeated, repeated_status = condition_love_cover(conditioned, valid_rings)
        if not np.array_equal(status, repeated_status) or not np.allclose(
            conditioned, repeated, rtol=0, atol=1e-12, equal_nan=True
        ):
            pytest.fail("Repeated numerical conditioning changed the valid result")
        captures.append((before, conditioned.copy(), status.copy()))
        return conditioned, status

    monkeypatch.setattr(local, "condition_love_cover", observe)
    pollen, regional, parameters, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=4,
        stochastic=True,
        seed=17,
        retain_samples=True,
    )
    result = local.run_love(pollen, regional, parameters["ppes"], rings, config)
    assert len(captures) == 1
    raw, conditioned, status = captures[0]
    np.testing.assert_array_equal(result.samples["raw_cover"], raw)
    np.testing.assert_array_equal(result.samples["cover"], conditioned)
    assert np.any(raw[np.isfinite(raw)] < 0)
    assert np.any(status == "valid")

    request, _ = _exact(np.array([-1.0, 2.0]))
    invalid = [
        {**request, "clipped": [1, 2], "total": 3},
        {**request, "clipped": [2, 0]},
        {**request, "total": 0},
        {"raw": [-1, 0], "clipped": [0, 0], "total": 0},
    ]
    for item in invalid:
        if _check(executable, item):
            pytest.fail("Conditioning checker accepted a changed or zero-mass vector")


def test_conditioning_precedes_averaging_and_refuses_zero_mass() -> None:
    raw = np.array([[[-1.0, 2.0]], [[2.0, 2.0]]])
    snapshot = raw.copy()
    closed, status = condition_love_cover(raw, np.array([True]))
    np.testing.assert_array_equal(raw, snapshot)
    assert status.tolist() == [["valid"], ["valid"]]
    np.testing.assert_allclose(closed[:, 0].mean(axis=0), [0.25, 0.75])
    after_mean, _ = condition_love_cover(
        raw.mean(axis=0, keepdims=True), np.array([True])
    )
    np.testing.assert_allclose(after_mean[0, 0], [0.2, 0.8])
    with pytest.raises(LoveCoverDrawError) as failure:
        condition_love_cover(np.array([[[-1.0, 0.0]]]), np.array([True]))
    assert failure.value.reason_code == "no_valid_love_cover_draws"


def test_grouped_conditioning_on_actual_love_consumer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Compare two grouping orders for the actual signed LOVE draw population."""
    import csv
    import hashlib
    import io
    import warnings

    selected = os.environ.get("BIJUX_LRA_LOVE_GROUPED_CONDITIONING_CHECKER")
    if selected is None:
        pytest.skip("Compiled grouped conditioning checker was not selected")
    executable = Path(selected)

    def request(groups: list[list[float]]) -> dict[str, Any]:
        fractions = [
            [Fraction.from_float(float(value)) for value in group] for group in groups
        ]
        scale = math.lcm(*(value.denominator for group in fractions for value in group))
        encoded = [
            [value.numerator * (scale // value.denominator) for value in group]
            for group in fractions
        ]
        post = [sum(max(value, 0) for value in group) for group in encoded]
        pre = [max(sum(group), 0) for group in encoded]
        return {
            "groups": encoded,
            "post": post,
            "pre": pre,
            "postTotal": sum(post),
            "preTotal": sum(pre),
        }

    def bind_groups(
        names: tuple[str, ...], values: np.ndarray, layout: tuple[tuple[str, ...], ...]
    ) -> list[list[float]]:
        flattened = tuple(name for group in layout for name in group)
        if (
            len(names) != len(values)
            or len(set(names)) != len(names)
            or flattened != names
        ):
            raise ValueError("Grouped taxon roster differs")
        positions = {name: index for index, name in enumerate(names)}
        return [[float(values[positions[name]]) for name in group] for group in layout]

    control = request([[-1.0, 2.0], [1.0]])
    assert _check(executable, control)
    assert Fraction(control["post"][0], control["postTotal"]) == Fraction(2, 3)
    assert Fraction(control["pre"][0], control["preTotal"]) == Fraction(1, 2)
    positive = request([[1.0, 2.0], [3.0]])
    assert _check(executable, positive)
    assert (
        positive["post"] == positive["pre"]
        and positive["postTotal"] == positive["preTotal"]
    )
    homogeneous = request([[-2.0, -1.0], [3.0, 4.0]])
    assert _check(executable, homogeneous)
    assert homogeneous["post"] == homogeneous["pre"]
    assert homogeneous["postTotal"] == homogeneous["preTotal"]
    assert not _check(executable, request([]))
    assert not _check(executable, request([[], [1.0]]))
    assert not _check(executable, request([[-1.0], [0.0]]))
    assert not _check(executable, request([[-2.0, 1.0]]))
    invalid = dict(control)
    invalid["post"] = [1, 1]
    assert not _check(executable, invalid)
    invalid = dict(control)
    invalid["groups"] = [[-1, 3], [1]]
    assert not _check(executable, invalid)
    grouped_raw = np.array([[[1.0, 1.0]]])
    grouped_result, grouped_status = condition_love_cover(grouped_raw, np.array([True]))
    assert grouped_status.tolist() == [["valid"]]
    np.testing.assert_allclose(grouped_result[0, 0], [0.5, 0.5], rtol=0, atol=1e-15)
    ungrouped_result, _ = condition_love_cover(
        np.array([[[-1.0, 2.0, 1.0]]]), np.array([True])
    )
    np.testing.assert_allclose(
        [sum(ungrouped_result[0, 0, :2]), ungrouped_result[0, 0, 2]],
        [2 / 3, 1 / 3],
        rtol=0,
        atol=1e-15,
    )
    with pytest.raises(LoveCoverDrawError):
        condition_love_cover(np.array([[[-1.0, 0.0]]]), np.array([True]))

    pollen, regional, parameters, rings = load_love_example()
    axis = tuple(str(name) for name in pollen.columns[1:])
    if (
        tuple(parameters["ppes"]["Taxon"]) != axis
        or tuple(regional.columns[1:]) != axis
    ):
        pytest.fail("LOVE input taxon axis differs", pytrace=False)
    trace = Path(
        "reports/science/analytical-love-ring-sensitivity/source-trace-cells.csv"
    ).read_bytes()
    if (
        hashlib.sha256(trace).hexdigest()
        != "67ee3cc858b18b5b5c5383b7a99a683d397e8886b521bb4ae92458f0767747b6"
    ):
        pytest.fail("LOVE source trace identity differs", pytrace=False)
    trace_rows = [
        row
        for row in csv.DictReader(io.StringIO(trace.decode("utf-8"), newline=""))
        if row["scenario"] == "baseline"
    ]
    if len(trace_rows) != 100:
        pytest.fail("LOVE source trace shape differs", pytrace=False)
    for ring in range(1, 11):
        rows = [row for row in trace_rows if int(row["ring"]) == ring]
        if tuple(row["taxon"] for row in rows) != axis or any(
            bool(row["mean"]) != (ring > 7) for row in rows
        ):
            pytest.fail(
                "LOVE source trace roster or missingness differs", pytrace=False
            )
    layout = (axis[:2], axis[2:])
    for bad_layout in ((axis[:1] + axis[:1], axis[2:]), (axis[:1], axis[2:])):
        with pytest.raises(ValueError, match="roster"):
            bind_groups(axis, np.ones(len(axis)), bad_layout)
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=1,
        stochastic=False,
        retain_samples=True,
    )
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        result = local.run_love(pollen, regional, parameters["ppes"], rings, config)
    raw = result.samples["raw_cover"]
    conditioned = result.samples["cover"]
    assert raw.shape == conditioned.shape == (1, 10, len(axis))
    assert result.auxiliary["valid_ring"].tolist() == [False] * 7 + [True] * 3
    for ring in range(7, 10):
        baseline = [row for row in trace_rows if int(row["ring"]) == ring + 1]
        if tuple(row["taxon"] for row in baseline) != axis or any(
            not row["mean"] for row in baseline
        ):
            pytest.fail("LOVE source trace axis differs", pytrace=False)
        values = raw[0, ring]
        if not np.allclose(
            values, [float(row["mean"]) for row in baseline], rtol=0, atol=1e-10
        ):
            pytest.fail("LOVE source trace values differ", pytrace=False)
        groups = bind_groups(axis, values, layout)
        witness = request(groups)
        if not _check(executable, witness):
            pytest.fail(
                "Grouped conditioning checker refused source draw", pytrace=False
            )
        post = witness["post"]
        post_total = witness["postTotal"]
        assert isinstance(post, list) and isinstance(post_total, int)
        np.testing.assert_allclose(
            [sum(conditioned[0, ring, :2]), sum(conditioned[0, ring, 2:])],
            [post[0] / post_total, post[1] / post_total],
            rtol=0,
            atol=1e-12,
        )
        grouped = np.array([[[sum(group) for group in groups]]])
        grouped_cover, grouped_status = condition_love_cover(grouped, np.array([True]))
        assert grouped_status.tolist() == [["valid"]]
        pre, pre_total = witness["pre"], witness["preTotal"]
        assert isinstance(pre, list) and isinstance(pre_total, int)
        np.testing.assert_allclose(
            grouped_cover[0, 0],
            [pre[0] / pre_total, pre[1] / pre_total],
            rtol=0,
            atol=1e-12,
        )
