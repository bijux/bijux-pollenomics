"""Check exact directional identities against the retained consumer."""

from fractions import Fraction as F
import json
from math import lcm
import os
from pathlib import Path
import subprocess
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.aggregation import (
    band_index,
    cell_area_km2,
)
from bijux_pollenomics_dev.landscape_history.landclim.classification import (
    GROUPS,
    classify_means,
)
from bijux_pollenomics_dev.landscape_history.landclim.directional_change import (
    summarize_directions,
)
from bijux_pollenomics_dev.landscape_history.landclim.directional_witness import (
    decompose,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS, load_cells
from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
    reconcile_published_cells,
)


def _changes(value: F) -> dict[str, F]:
    return {name: value if name == "conifers" else F() for name in GROUPS}


def test_exact_direction_and_cancellation_with_opposite_signs() -> None:
    rows = [("a", F(1), _changes(F(4))), ("b", F(3), _changes(F(-2)))]
    result = decompose(rows)
    groups = cast(dict[str, dict[str, F]], result["groups"])
    assert groups["conifers"] == {
        "positive": F(1),
        "negative": F(3, 2),
        "signed": F(-1, 2),
    }
    assert result["within"] == F(5, 4)
    assert result["between"] == F(1, 4)
    assert result["cancellation"] == F(1)
    # The represented group sum is intentionally not forced closed.
    assert result["closure_residual"] == F(-1, 2)
    assert decompose(list(reversed(rows))) == result
    altered_weight = decompose(
        [("a", F(1), _changes(F(4))), ("b", F(2), _changes(F(-2)))]
    )
    assert altered_weight["cancellation"] != result["cancellation"]
    assert decompose(rows[:1])["cancellation"] == 0
    reversed_result = decompose(
        [
            (cell, weight, {k: -v for k, v in changes.items()})
            for cell, weight, changes in rows
        ]
    )
    assert reversed_result["cancellation"] == result["cancellation"]
    assert reversed_result["closure_residual"] == F(1, 2)


def test_one_sided_and_invalid_cohorts_are_explicit() -> None:
    result = decompose([("a", F(1), _changes(F(1))), ("b", F(2), _changes(F(2)))])
    assert result["cancellation"] == 0 and result["within"] == result["between"]
    with pytest.raises(ValueError, match="nonempty"):
        decompose([])
    with pytest.raises(ValueError, match="identities"):
        decompose([("a", F(1), _changes(F(1))), ("a", F(1), _changes(F(2)))])
    with pytest.raises(ValueError, match="area weights"):
        decompose([("a", F(0), _changes(F(1)))])
    with pytest.raises(ValueError, match="area weights"):
        decompose([("a", F(-1), _changes(F(1)))])
    incomplete = _changes(F(1))
    del incomplete["cereals"]
    with pytest.raises(ValueError, match="group axis"):
        decompose([("a", F(1), incomplete)])


def _source_requests() -> list[dict[str, int]]:
    root = Path(
        os.environ.get(
            "BIJUX_LANDCLIM_REPOSITORY", str(Path(__file__).resolve().parents[5])
        )
    )
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    lookup = {(c.grid_id, (c.younger_bp, c.older_bp)): c for c in cells}
    universe = {c.grid_id for c in cells}
    complete = {
        grid
        for grid in universe
        if all(
            (grid, window) in lookup and lookup[grid, window].status == "eligible"
            for window in WINDOWS[:8]
        )
    }
    checked = 0
    residuals: list[F] = []
    requests = []
    for index in range(7):
        first, second = WINDOWS[index + 1], WINDOWS[index]
        consumer = summarize_directions(cells, first, second)
        for band, reported in enumerate(consumer):
            selected = sorted(
                grid
                for grid in complete
                if band_index(lookup[grid, first].latitude, 5) == band
            )
            assert reported["grid_ids"] == selected
            if not selected:
                assert reported["groups"] is None
                continue
            rows = []
            for grid in selected:
                old, new = lookup[grid, first], lookup[grid, second]
                assert (old.latitude, old.longitude) == (new.latitude, new.longitude)
                a, b = classify_means(old.estimates), classify_means(new.estimates)
                changes = {
                    name: F(cast(float, b[name])) - F(cast(float, a[name]))
                    for name in GROUPS
                }
                rows.append((grid, F(cell_area_km2(old.latitude)), changes))
            result = decompose(rows)
            assert result["cell_ids"] == tuple(selected)
            groups = cast(dict[str, dict[str, F]], result["groups"])
            for group, values in groups.items():
                p, n, s = values["positive"], values["negative"], values["signed"]
                assert s == p - n and abs(s) <= p + n
                assert (p + n - abs(s)) / 2 == min(p, n)
                scale = lcm(p.denominator, n.denominator)
                assert all(
                    (value * scale).denominator == 1
                    for value in (p, n, s, abs(s), min(p, n))
                )
                requests.append(
                    {
                        "positive": int(p * scale),
                        "negative": int(n * scale),
                        "signed": int(s * scale),
                        "absolute": int(abs(s) * scale),
                        "cancellation": int(min(p, n) * scale),
                    }
                )
                for source, key in (
                    (p, "positive_pp"),
                    (n, "negative_pp"),
                    (s, "signed_pp"),
                ):
                    assert float(source) == reported["groups"][group][key]
                checked += 1
            within, between, cancellation = (
                cast(F, result[name]) for name in ("within", "between", "cancellation")
            )
            assert within - between == cancellation
            for exact, key in (
                (within, "within_cell_pp"),
                (between, "band_mean_pp"),
                (cancellation, "cancellation_pp"),
            ):
                assert float(exact) == pytest.approx(reported[key], abs=1e-10, rel=0)
            residuals.append(cast(F, result["closure_residual"]))
    assert checked == 140
    assert any(value != 0 for value in residuals)
    return requests


def test_all_retained_transitions_and_bands_reconcile() -> None:
    assert len(_source_requests()) == 140


def test_retained_directional_cancellation_checker() -> None:
    checker = os.environ.get("BIJUX_LRA_DIRECTIONAL_CHECKER")
    if checker is None:
        pytest.skip("Compiled directional cancellation checker not selected")
    requests = _source_requests()
    changed = {**requests[0], "cancellation": requests[0]["cancellation"] + 1}
    source = requests + [
        changed,
        {"positive": 0, "negative": 0, "signed": 0, "absolute": 0, "cancellation": 0},
    ]
    result = subprocess.run(
        [checker],
        input=json.dumps(source),
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    decisions: Any = json.loads(result.stdout)
    assert decisions == [True] * len(requests) + [False, True]
