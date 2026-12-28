"""Independent exact identity checks for represented LandClim support means."""

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import hashlib
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.aggregation import cell_area_km2
from bijux_pollenomics_dev.landscape_history.landclim.classification import (
    classify_means,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
    SOURCE,
    SOURCE_PATHS,
    WINDOWS,
    CellWindow,
    load_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
    PREDECESSOR_RECEIPT,
    reconcile_published_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.support_decomposition import (
    decompose,
)
from bijux_pollenomics_dev.landscape_history.landclim.support_geometry import (
    Population,
    compare,
    latitude_regimes,
)
from bijux_pollenomics_dev.landscape_history.landclim.support_geometry_certificate import (
    certified_support,
)
from bijux_pollenomics_dev.landscape_history.landclim.support_geometry_source import (
    reconcile_published_geometry,
)


def _witness(
    old: dict[str, Fraction], new: dict[str, Fraction], weights: dict[str, Fraction]
) -> dict[str, Fraction | None]:
    """Independently form normalized means and their exact telescoping terms."""
    used = set(old) | set(new)
    if set(weights) != used or any(value <= 0 for value in weights.values()):
        raise ValueError("Weights must bind exactly to positive population cells")
    shared = set(old) & set(new)

    def mean(values: dict[str, Fraction], ids: set[str]) -> Fraction | None:
        if not ids:
            return None
        return sum((values[key] * weights[key] for key in ids), Fraction()) / sum(
            (weights[key] for key in ids), Fraction()
        )

    a, b = mean(old, set(old)), mean(new, set(new))
    x, y = mean(old, shared), mean(new, shared)
    difference = b - a if a is not None and b is not None else None
    left = x - a if x is not None and a is not None else None
    within = y - x if y is not None and x is not None else None
    right = b - y if b is not None and y is not None else None
    if shared:
        assert difference is not None and left is not None
        assert within is not None and right is not None
        assert difference == left + within + right
    return {
        "older_mean": a,
        "older_intersection_mean": x,
        "younger_intersection_mean": y,
        "younger_mean": b,
        "difference_pp": difference,
        "older_support_pp": left,
        "within_cell_pp": within,
        "newer_support_pp": right,
    }


def _population(
    cells: tuple[CellWindow, ...], window: tuple[int, int], band: int
) -> dict[str, CellWindow]:
    south, north = 55 + 3 * band, 58 + 3 * band
    return {
        c.grid_id: c
        for c in cells
        if c.status == "eligible"
        and (c.younger_bp, c.older_bp) == window
        and south <= c.latitude
        and (c.latitude < north or (band == 4 and c.latitude == north))
    }


def _compare(
    result: dict[str, Any],
    old: dict[str, CellWindow],
    new: dict[str, CellWindow],
    metric: str,
    weights: dict[str, Fraction],
) -> None:
    shared = set(old) & set(new)
    for name, ids in (
        ("older", set(old)),
        ("intersection", shared),
        ("younger", set(new)),
    ):
        assert result[name]["grid_ids"] == sorted(ids)
        assert result[name]["count"] == len(ids)
        if ids:
            total = sum((weights[k] for k in ids), Fraction())
            assert result[name]["weights"] == pytest.approx(
                {k: float(weights[k] / total) for k in ids}, rel=2e-15, abs=0
            )

    def value(cell: CellWindow) -> Fraction:
        component = classify_means(cell.estimates)[metric]
        assert component is not None
        return Fraction.from_float(component)

    old_values = {k: value(c) for k, c in old.items()}
    new_values = {k: value(c) for k, c in new.items()}
    expected = _witness(old_values, new_values, weights)
    for name, expected_value in expected.items():
        assert result["metrics"][metric][name] == (
            float(expected_value) if expected_value is not None else None
        )


def test_all_source_transitions_have_exact_represented_support_identity() -> None:
    root = Path(os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path.cwd())).resolve()
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)

    def pins() -> dict[str, str]:
        return {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in paths}

    before = pins()
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    comparisons = 0
    for index in range(len(WINDOWS) - 1):
        older, younger = WINDOWS[index + 1], WINDOWS[index]
        result = decompose(cells, older, younger)
        for band in range(5):
            old, new = (
                _population(cells, older, band),
                _population(cells, younger, band),
            )
            weights = {
                k: Fraction.from_float(cell_area_km2(c.latitude))
                for k, c in (old | new).items()
            }
            row = result[band]
            assert "cereal_share_non_tree" not in row["metrics"]
            for metric in row["metrics"]:
                _compare(row, old, new, metric, weights)
                comparisons += 1
    assert comparisons == 1200
    old = _population(cells, WINDOWS[1], 1)
    new = _population(cells, WINDOWS[0], 1)
    weights = {
        k: Fraction.from_float(cell_area_km2(c.latitude))
        for k, c in (old | new).items()
    }
    original = decompose(cells, WINDOWS[1], WINDOWS[0])[1]
    changed_ids = deepcopy(original)
    changed_ids["older"]["grid_ids"][0] = "unrelated-grid"
    with pytest.raises(AssertionError):
        _compare(changed_ids, old, new, "source_OL", weights)
    changed_weights = deepcopy(original)
    key = changed_weights["older"]["grid_ids"][0]
    changed_weights["older"]["weights"][key] *= 2
    with pytest.raises(AssertionError):
        _compare(changed_weights, old, new, "source_OL", weights)
    old = _population(cells, WINDOWS[1], 3)
    new = _population(cells, WINDOWS[0], 3)
    assert set(old) & set(new) == {"1235", "1336"}
    assert not set.intersection(*[set(_population(cells, w, 3)) for w in WINDOWS[:8]])
    assert before == pins()


def test_changed_support_weights_and_missing_cohorts_are_not_silent() -> None:
    old = {"a": Fraction(10), "b": Fraction(40)}
    new = {"b": Fraction(70), "c": Fraction(90)}
    weights = {"a": Fraction(1), "b": Fraction(2), "c": Fraction(3)}
    baseline = _witness(old, new, weights)
    changed_weight = _witness(old, new, {**weights, "b": Fraction(4)})
    assert changed_weight["difference_pp"] != baseline["difference_pp"]
    changed_identity = _witness({"a": old["a"]}, new, weights)
    assert changed_identity["within_cell_pp"] is None
    assert changed_identity["difference_pp"] is not None
    with pytest.raises(ValueError, match="bind exactly"):
        _witness(old, new, {"a": Fraction(1), "b": Fraction(2)})
    with pytest.raises(ValueError, match="positive"):
        _witness(old, new, {**weights, "b": Fraction(0)})
    absent = _witness({}, new, {"b": Fraction(2), "c": Fraction(3)})
    assert absent["difference_pp"] is None and absent["within_cell_pp"] is None


def test_compiled_support_signs_on_retained_cells() -> None:
    """Check represented support reversal, keeping absent intersections unavailable."""
    import json
    from math import lcm
    import subprocess

    checker = os.environ.get("BIJUX_LRA_LANDCLIM_SUPPORT_SIGN_CHECKER")
    if not checker:
        pytest.skip("Compiled support-sign checker was not selected")

    def encoded(witness: dict[str, Fraction | None]) -> dict[str, object] | None:
        names = (
            "older_mean",
            "older_intersection_mean",
            "younger_intersection_mean",
            "younger_mean",
        )
        values = [witness[name] for name in names]
        if any(value is None for value in values):
            return None
        exact = [value for value in values if value is not None]
        denominator = lcm(*(value.denominator for value in exact))
        old, shared_old, shared_new, new = [int(value * denominator) for value in exact]
        net, matched = new - old, shared_new - shared_old
        support = (shared_old - old) + (new - shared_new)
        return {
            "denominator": denominator,
            "older": old,
            "olderShared": shared_old,
            "youngerShared": shared_new,
            "younger": new,
            "net": net,
            "matched": matched,
            "support": support,
            "reversed": (matched > 0 > net) or (matched < 0 < net),
        }

    def check(rows: list[dict[str, object]], **sections: object) -> tuple[int, str]:
        result = subprocess.run(
            [checker],
            input=json.dumps({"rows": rows, **sections}),
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )
        return result.returncode, result.stdout

    root = Path(os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path.cwd())).resolve()
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)
    before = {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in paths}
    cells = load_cells(root)
    reconcile_published_geometry(root, cells)
    rows: list[dict[str, object]] = []
    unavailable = 0
    transitions = []
    for index in range(len(WINDOWS) - 1):
        older, younger = WINDOWS[index + 1], WINDOWS[index]
        result = decompose(cells, older, younger)
        transitions.append({"older_bp": older, "younger_bp": younger, "bands": result})
        for band in range(5):
            old, new = (
                _population(cells, older, band),
                _population(cells, younger, band),
            )
            weights = {
                key: Fraction.from_float(cell_area_km2(cell.latitude))
                for key, cell in (old | new).items()
            }
            for metric in result[band]["metrics"]:
                _compare(result[band], old, new, metric, weights)

                def value(cell: CellWindow, name: str) -> Fraction:
                    component = classify_means(cell.estimates)[name]
                    if component is None:
                        raise ValueError("Represented metric is unavailable")
                    return Fraction.from_float(component)

                old_values = {key: value(cell, metric) for key, cell in old.items()}
                new_values = {key: value(cell, metric) for key, cell in new.items()}
                item = encoded(_witness(old_values, new_values, weights))
                if item is None:
                    unavailable += 1
                else:
                    rows.append(item)
    assert unavailable == 50
    assert len(rows) == 1150
    assert sum(row["reversed"] is True for row in rows) == 41
    assert check(rows) == (0, "accepted\n")
    executable = Path(checker).resolve(strict=True)
    certificate = certified_support(
        cells,
        transitions,
        checker=executable,
        checker_sha256=hashlib.sha256(executable.read_bytes()).hexdigest(),
    )
    verdicts = [
        row["sign_verdict"]
        for transition in certificate["transitions"]
        for band in transition["bands"]
        for row in band["metrics"].values()
    ]
    assert len(verdicts) == 1200
    assert verdicts.count("strict_reversal") == 41
    assert verdicts.count("unavailable") == 50
    assert verdicts.count("unresolved") == 0
    north = certificate["transitions"][0]["bands"][3]
    assert north["intersection"]["grid_ids"] == ["1235", "1336"]
    assert north["metrics"]["source_OL"]["sign_verdict"] != "unavailable"
    assert before == {
        p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in paths
    }

    control = encoded(
        _witness({"a": Fraction(1)}, {"a": Fraction(1)}, {"a": Fraction(1)})
    )
    assert control is not None and control["reversed"] is False
    assert check([control]) == (0, "accepted\n")
    changed = dict(control)
    changed["reversed"] = True
    assert check([changed]) == (1, "rejected\n")
    changed = dict(control)
    changed["denominator"] = 0
    assert check([changed]) == (1, "rejected\n")
    changed = dict(control)
    changed["support"] = 1
    assert check([changed]) == (1, "rejected\n")
    assert check([]) == (1, "rejected\n")
    assert check([control], enclosures=[]) == (1, "rejected\n")
    enclosure = {
        "denominator": 1,
        "netLower": -2,
        "netUpper": -1,
        "matchedLower": 1,
        "matchedUpper": 2,
        "verdict": 0,
    }
    assert check([control], enclosures=[enclosure]) == (0, "accepted\n")
    assert check([control], enclosures=[{**enclosure, "netUpper": 0}]) == (
        1,
        "rejected\n",
    )
    assert check(
        [control], enclosures=[{**enclosure, "netUpper": 0, "verdict": 2}]
    ) == (0, "accepted\n")
    assert check([control], enclosures=[{**enclosure, "matchedLower": 3}]) == (
        1,
        "rejected\n",
    )
    assert (
        encoded(
            _witness(
                {"a": Fraction(1)},
                {"b": Fraction(2)},
                {"a": Fraction(1), "b": Fraction(1)},
            )
        )
        is None
    )


def test_exact_public_geometry_rejects_rounded_ring_and_same_latitude_owner_swap(
    tmp_path: Path,
) -> None:
    """Require exact vertices and native value owners despite equal latitude weights."""
    root = Path(os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path.cwd())).resolve()
    cells = load_cells(root)
    first = next(
        c
        for c in cells
        if c.grid_id == "927" and (c.younger_bp, c.older_bp) == WINDOWS[0]
    )
    second = next(
        c
        for c in cells
        if c.grid_id == "929" and (c.younger_bp, c.older_bp) == WINDOWS[0]
    )
    assert first.latitude == second.latitude and first.estimates != second.estimates
    altered = tuple(
        replace(cell, estimates=second.estimates)
        if cell is first
        else replace(cell, estimates=first.estimates)
        if cell is second
        else cell
        for cell in cells
    )
    with pytest.raises(ValueError, match="values differ"):
        reconcile_published_geometry(root, altered)

    from decimal import Decimal
    import json

    source = json.loads((root / SOURCE).read_bytes(), parse_float=Decimal)
    feature = next(
        row
        for row in source["features"]
        if (
            row["properties"].get("dataset_id") == "937075"
            and row["properties"].get("country") == "Sweden"
            and str(row["properties"].get("parent_grid_record_id")) == "927"
            and row["properties"].get("time_start_bp") == WINDOWS[0][0]
        )
    )
    isolated = tmp_path / SOURCE
    isolated.parent.mkdir(parents=True)
    ring = feature["geometry"]["coordinates"][0]
    token = str(ring[0][1])
    # Alter only the first exact coordinate while preserving its binary64 value.
    assert float(token) == float(Decimal(token) + Decimal("0.00000000000000001"))
    marker = "altered-vertex-token"
    ring[0][1] = marker
    normalized = json.dumps(source, default=float)
    isolated.write_text(
        normalized.replace(
            f'"{marker}"', str(Decimal(token) + Decimal("0.00000000000000001"))
        )
    )
    assert load_cells(tmp_path) == cells
    with pytest.raises(ValueError, match="Exact normalized rectangle differs"):
        reconcile_published_geometry(tmp_path, cells)


def test_exact_cancellation_and_half_open_regimes_use_the_retained_grid() -> None:
    """Keep identical support terms at zero and preserve the endpoint roster."""
    root = Path(os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path.cwd())).resolve()
    cells = load_cells(root)
    old = Population.from_cells(_population(cells, WINDOWS[1], 1).values())
    newest = Population.from_cells(_population(cells, WINDOWS[0], 1).values())
    empty = Population.from_cells(())
    unchanged, verdict = compare(old, old, old, old, "source_OL")
    assert verdict == "no_strict_reversal"
    for field in (
        "difference_pp",
        "older_support_pp",
        "within_cell_pp",
        "newer_support_pp",
    ):
        value = unchanged[field]
        assert value is not None and value.as_strings() == ("0", "0")
    missing, verdict = compare(old, empty, empty, newest, "source_OL")
    assert verdict == "unavailable"
    assert missing["difference_pp"] is not None and missing["within_cell_pp"] is None
    regions = latitude_regimes(cells)
    assert [
        (row["lower"], row["upper"], row["both_endpoints_included"]) for row in regions
    ] == [
        ("-1/2", "-1/2", True),
        ("-1/2", "1/2", False),
        ("1/2", "1/2", True),
    ]
    assert regions[0]["grid_ids"] != regions[1]["grid_ids"] == regions[2]["grid_ids"]
