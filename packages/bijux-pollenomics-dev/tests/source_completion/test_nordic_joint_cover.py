"""Exact common-mixture certificates against retained LandClim cells."""

from dataclasses import replace
from fractions import Fraction as F
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.nordic_joint_cover import (
    Cell,
    attained_cover,
    certify,
    check_certificate,
    retained_panels,
    solve,
)


def test_common_weight_dual_certificate_and_corruption() -> None:
    cells = (Cell("a", F(18), F(0)), Cell("b", F(10), F(8)))
    result = solve(cells)
    assert result.shortfall == 4 and result.pure_shortfall == 8
    assert dict(result.weights) == {"a": F(1, 2), "b": F(1, 2)}
    certify(cells, result)
    with pytest.raises(ValueError, match="attainable"):
        certify(cells, replace(result, shortfall=F(0)))
    with pytest.raises(ValueError, match="weights"):
        certify(cells, replace(result, weights=(("a", F(1)), ("b", F(1)))))
    with pytest.raises(ValueError, match="Dual"):
        certify(cells, replace(result, dual=F(0)))
    with pytest.raises(ValueError, match="duplicated"):
        solve((cells[0], cells[0]))


def test_retained_nordic_joint_maxima() -> None:
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    source = Path(
        os.environ.get(
            "BIJUX_NORDIC_COVER_SOURCE",
            str(
                root
                / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
            ),
        )
    )
    panels = retained_panels(source)
    results = {k: solve(v) for k, v in panels.items() if len(v) > 1}
    assert len(results) == 99
    assert sum(r.shortfall > 0 for r in results.values()) == 77
    fin = results["Finland", 100, 350]
    assert float(fin.maximum_ol) == pytest.approx(68.991534, abs=0.0000005)
    assert float(fin.maximum_al) == pytest.approx(18.294200, abs=0.0000005)
    assert float(fin.pure_shortfall) == pytest.approx(18.294200, abs=0.0000005)
    assert float(fin.shortfall) == pytest.approx(9.969114, abs=0.0000005)
    paired = attained_cover(panels["Finland", 100, 350], fin)
    assert paired == (fin.maximum_ol - fin.shortfall, fin.maximum_al - fin.shortfall)
    weights = dict(fin.weights)
    assert set(weights) == {"1138", "1295"} and float(weights["1138"]) == pytest.approx(
        0.455067, abs=0.0000005
    )
    den = results["Denmark", 1200, 1700]
    assert den.shortfall == 0 and dict(den.weights) == {"824": F(1)}
    selected = os.environ.get("BIJUX_LRA_JOINT_COVER_CHECKER")
    if selected:
        for key in results:
            check_certificate(panels[key], results[key], Path(selected))


def test_compiled_common_weight_checker() -> None:
    selected = os.environ.get("BIJUX_LRA_JOINT_COVER_CHECKER")
    if not selected:
        pytest.skip("Compiled joint cover checker was not supplied")
    checker = Path(selected)
    cells = (Cell("a", F(18), F(0)), Cell("b", F(10), F(8)))
    check_certificate(cells, solve(cells), checker)
    entries = [
        {"first": 0, "second": 8, "weight": 1},
        {"first": 8, "second": 0, "weight": 1},
    ]
    request = {
        "cells": entries,
        "lambda": 1,
        "scale": 2,
        "bound": 4,
        "pure": 8,
    }
    valid = subprocess.run(
        [str(checker)],
        input=json.dumps(request, sort_keys=True, separators=(",", ":")).encode(),
        capture_output=True,
        check=False,
    )
    assert (valid.returncode, valid.stdout) == (0, b"accepted\n")
    # A separate second-metric allocation must not be silently ignored.
    split_weights = dict(
        request,
        cells=[
            {**entries[0], "secondWeight": 0},
            {**entries[1], "secondWeight": 2},
        ],
    )
    top_level_extra = dict(request, secondWeights=[0, 2])
    missing_weight = dict(
        request,
        cells=[{k: v for k, v in entries[0].items() if k != "weight"}, entries[1]],
    )
    for malformed in (split_weights, top_level_extra, missing_weight):
        rejected = subprocess.run(
            [str(checker)],
            input=json.dumps(malformed, sort_keys=True, separators=(",", ":")).encode(),
            capture_output=True,
            check=False,
        )
        assert (rejected.returncode, rejected.stdout) == (1, b"rejected\n")
    duplicate_weight = (
        b'{"bound":4,"cells":[{"first":0,"second":8,"weight":0,"weight":1},'
        b'{"first":8,"second":0,"weight":1}],"lambda":1,"pure":8,"scale":2}'
    )
    duplicate = subprocess.run(
        [str(checker)], input=duplicate_weight, capture_output=True, check=False
    )
    assert (duplicate.returncode, duplicate.stdout) == (1, b"rejected\n")
    wrong_pure = dict(request, pure=7)
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(wrong_pure, sort_keys=True, separators=(",", ":")).encode(),
        capture_output=True,
        check=False,
    )
    assert (process.returncode, process.stdout) == (1, b"rejected\n")
    entries[0]["second"] = 7
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(request, sort_keys=True, separators=(",", ":")).encode(),
        capture_output=True,
        check=False,
    )
    assert (process.returncode, process.stdout) == (1, b"rejected\n")
