"""Compare signed analytical LOVE with a scoped exact equation witness."""

from __future__ import annotations

import csv
from fractions import Fraction
import hashlib
import io
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.reconstruction import analytical
from bijux_pollenomics_lra.resources.examples import load_love_example

_ARCHIVE = Path("packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz")
_ARCHIVE_SHA = "ea496ae82807b52c9dd3d4b39b4dfa294bfac4068e20184ce56187bff70caf5c"
_RETAINED = Path(
    "data/method-certification/source-locked-linux-r/reference-bundle/oracle/C0019.csv"
)
_RETAINED_SHA = "ceac89bc9b2f911e262aad918d6df3a049b7eda28d994eb03a9cd5ac1c97240e"
_TOLERANCE = Fraction(1, 10**10)


def _request(executable: Path, request: object) -> bool:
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
        pytest.fail("LOVE equation checker returned an invalid response")
    return response.returncode == 0


def _reference(
    counts: np.ndarray, ppe: np.ndarray, regional: np.ndarray
) -> tuple[list[dict[str, int]], list[Fraction]]:
    weights = [
        Fraction.from_float(float(count)) / Fraction.from_float(float(alpha))
        for count, alpha in zip(counts, ppe, strict=True)
    ]
    common_weight = math.lcm(*(weight.denominator for weight in weights))
    numerators = [
        weight.numerator * (common_weight // weight.denominator) for weight in weights
    ]
    total = sum(numerators)
    corrections = [Fraction.from_float(float(value)) for value in regional]
    common_region = math.lcm(*(value.denominator for value in corrections))
    region = [
        value.numerator * (common_region // value.denominator) for value in corrections
    ]
    region_sum = sum(region)
    exact = [
        Fraction(weight, total) * (1 + sum(corrections, Fraction())) - correction
        for weight, correction in zip(numerators, corrections, strict=True)
    ]
    requests = [
        {
            "weight": weight,
            "total": total,
            "regionSum": region_sum,
            "correction": correction,
            "regionDen": common_region,
            "result": value.numerator,
            "resultDen": value.denominator,
        }
        for weight, correction, value in zip(numerators, region, exact, strict=True)
    ]
    return requests, exact


def test_signed_equation_checks_actual_love_and_retained_r(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = os.environ.get("BIJUX_LRA_LOVE_EQUATION_CHECKER")
    if selected is None:
        pytest.skip("Compiled Lean checker was not selected")
    executable = Path(selected)
    if hashlib.sha256(_ARCHIVE.read_bytes()).hexdigest() != _ARCHIVE_SHA:
        pytest.fail("Pinned DISQOVER source archive differs")
    if hashlib.sha256(_RETAINED.read_bytes()).hexdigest() != _RETAINED_SHA:
        pytest.fail("Retained C0019 reference bytes differ")
    with _RETAINED.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 10 or any(row["kind"] != "numeric" for row in rows):
        pytest.fail("Retained C0019 reference shape differs")
    retained = np.array([float(row["value"]) for row in rows])
    owner = analytical._lov_arrays
    checked: list[list[dict[str, int]]] = []

    def observe(
        observed: np.ndarray,
        means: np.ndarray,
        errors: np.ndarray,
        use_error: bool,
        sr: object,
        generator: np.random.Generator,
        *,
        alpha: object | None,
        counts: object | None,
    ) -> np.ndarray:
        if use_error or alpha is not None or counts is not None:
            pytest.fail("Fixture must use deterministic source inputs")
        regional = np.asarray(sr, dtype=float)
        requests, expected = _reference(observed, means, regional)
        actual = owner(
            observed,
            means,
            errors,
            use_error,
            sr,
            generator,
            alpha=alpha,
            counts=counts,
        )
        if len(actual) != len(expected):
            pytest.fail("LOVE output axis length differs")
        for request, value, exact in zip(requests, actual, expected, strict=True):
            if not _request(executable, request):
                pytest.fail("Exact LOVE equation checker rejected a valid axis")
            if (
                not np.isfinite(value)
                or abs(Fraction.from_float(float(value)) - exact) > _TOLERANCE
            ):
                pytest.fail("LOVE output differs from exact input-rational reference")
        checked.append(requests)
        return actual

    monkeypatch.setattr(analytical, "_lov_arrays", observe)
    local, _, parameters, _ = load_love_example()
    parameters = dict(parameters)
    parameters["error"] = False
    actual = analytical.lov(
        local, np.linspace(0.01, 0.10, 10), parameters, stochastic=False
    )
    np.testing.assert_allclose(actual, retained, rtol=0, atol=1e-10)
    assert np.any(actual < 0)

    synthetic = pd.DataFrame({"age": [0], "A": [1], "B": [9]})
    ppe = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "fallspeed": [0.02, 0.03],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
        }
    )
    signed = analytical.lov(
        synthetic, [10.0, 0.0], {"ppes": ppe, "error": False}, stochastic=False
    )
    np.testing.assert_allclose(signed, [-8.9, 9.9], rtol=0, atol=1e-12)
    assert signed[0] < 0 and signed[1] > 1
    assert len(checked) == 2
    valid = checked[-1][0]
    for invalid in (
        {**valid, "result": -valid["result"]},
        {**valid, "correction": checked[-1][1]["correction"]},
        {**valid, "weight": checked[-1][1]["weight"]},
        {**valid, "weight": valid["total"] + 1},
        {**valid, "total": 0},
        {**valid, "regionDen": 0},
        {**valid, "resultDen": 0},
    ):
        if _request(executable, invalid):
            pytest.fail("LOVE equation checker accepted an altered signed witness")


def test_signed_panel_closure_on_actual_love_consumer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Bind a represented signed panel to the actual analytical consumer inputs."""
    from copy import deepcopy
    import warnings

    from bijux_pollenomics_lra.api import LoveConfig, run_love

    selected = os.environ.get("BIJUX_LRA_LOVE_SIGNED_PANEL_CHECKER")
    if selected is None:
        pytest.skip("Compiled signed panel checker was not selected")
    executable = Path(selected)
    local, regional, parameters, rings = load_love_example()
    axis = tuple(str(value) for value in local.columns[1:])
    owner = analytical._lov_arrays
    checked: list[dict[str, Any]] = []
    outputs: list[np.ndarray] = []

    def panel_request(
        names: tuple[str, ...],
        expected_axis: tuple[str, ...],
        requests: list[dict[str, int]],
    ) -> dict[str, Any]:
        if names != expected_axis or len(names) != len(requests):
            raise ValueError("Signed panel taxon axis differs")
        if not requests:
            raise ValueError("Signed panel is empty")
        total = requests[0]["total"]
        region_sum = requests[0]["regionSum"]
        region_den = requests[0]["regionDen"]
        if any(
            (item["total"], item["regionSum"], item["regionDen"])
            != (total, region_sum, region_den)
            for item in requests
        ):
            raise ValueError("Signed panel shared terms differ")
        entries = [
            {
                "id": name,
                "weight": row["weight"],
                "correction": row["correction"],
                "result": row["weight"] * (region_den + region_sum)
                - row["correction"] * total,
            }
            for name, row in zip(names, requests, strict=True)
        ]
        return {
            "entries": entries,
            "total": total,
            "regionSum": region_sum,
            "regionDen": region_den,
        }

    def observe(
        observed: np.ndarray,
        means: np.ndarray,
        errors: np.ndarray,
        use_error: bool,
        sr: object,
        generator: np.random.Generator,
        *,
        alpha: object | None,
        counts: object | None,
    ) -> np.ndarray:
        if use_error or alpha is not None or counts is not None:
            pytest.fail("Expected deterministic LOVE inputs")
        requests, exact = _reference(observed, means, np.asarray(sr, dtype=float))
        panel = panel_request(axis, axis, requests)
        if not _request(executable, panel):
            pytest.fail("Signed panel checker rejected represented consumer inputs")
        actual = owner(
            observed,
            means,
            errors,
            use_error,
            sr,
            generator,
            alpha=alpha,
            counts=counts,
        )
        if any(
            not np.isfinite(value)
            or abs(Fraction.from_float(float(value)) - expected) > _TOLERANCE
            for value, expected in zip(actual, exact, strict=True)
        ):
            pytest.fail("LOVE result differs from represented signed reference")
        checked.append(panel)
        outputs.append(actual.copy())
        return actual

    monkeypatch.setattr(analytical, "_lov_arrays", observe)
    trace = Path(
        "reports/science/analytical-love-ring-sensitivity/source-trace-cells.csv"
    )
    trace_bytes = trace.read_bytes()
    if (
        hashlib.sha256(trace_bytes).hexdigest()
        != "67ee3cc858b18b5b5c5383b7a99a683d397e8886b521bb4ae92458f0767747b6"
    ):
        pytest.fail("Retained analytical LOVE trace identity differs")
    trace_rows = [
        row
        for row in csv.DictReader(io.StringIO(trace_bytes.decode("utf-8"), newline=""))
        if row["scenario"] == "baseline"
    ]
    if (
        len(trace_rows) != 100
        or tuple(parameters["ppes"]["Taxon"]) != axis
        or tuple(regional.columns[1:]) != axis
    ):
        pytest.fail("Retained LOVE source roster differs", pytrace=False)
    for ring in range(1, 11):
        group = [row for row in trace_rows if int(row["ring"]) == ring]
        if tuple(row["taxon"] for row in group) != axis or any(
            bool(row["mean"]) != (ring > 7) for row in group
        ):
            pytest.fail("Retained LOVE ring or taxon roster differs", pytrace=False)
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
    assert len(checked) == len(outputs) == 3
    assert any(np.any(output < 0) for output in outputs)
    for index, output in enumerate(outputs):
        np.testing.assert_array_equal(result.cover["mean"].iloc[index + 7], output)
        expected_trace = [
            float(row["mean"]) for row in trace_rows if int(row["ring"]) == index + 8
        ]
        if not np.allclose(output, expected_trace, rtol=0, atol=1e-10):
            pytest.fail("LOVE source trace values differ", pytrace=False)

    payload = checked[0]
    entries = payload["entries"]
    assert isinstance(entries, list) and len(entries) >= 2
    assert (
        sum(entry["result"] for entry in entries)
        == payload["total"] * payload["regionDen"]
    )
    altered = deepcopy(payload)
    altered["entries"].pop()
    assert not _request(executable, altered)
    altered = deepcopy(payload)
    altered["entries"][1]["id"] = altered["entries"][0]["id"]
    assert not _request(executable, altered)
    altered = deepcopy(payload)
    altered["entries"][0]["correction"] += 1
    altered["entries"][1]["correction"] -= 1
    assert not _request(executable, altered)
    altered = deepcopy(payload)
    altered["regionDen"] = 0
    assert not _request(executable, altered)
    with pytest.raises(ValueError, match="taxon axis"):
        panel_request(
            axis[::-1],
            axis,
            _reference(np.ones(len(axis)), np.ones(len(axis)), np.zeros(len(axis)))[0],
        )
