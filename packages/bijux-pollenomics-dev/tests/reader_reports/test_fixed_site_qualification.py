"""Bind the current constructed report without replacing issued evidence."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import runpy
import shutil
from typing import Any

import pytest

from bijux_pollenomics.reporting.presentation.report_portal.publication import (
    publish_report_portal,
)
from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
    load_routes,
)
from bijux_pollenomics.reporting.presentation.report_portal.scientific_qualifications import (
    validate_evidence,
)

ROOT = Path(__file__).resolve().parents[4]
REPORT = Path("docs/report/method-certification/fixed-site-covariance/report.json")
REPLAY = REPORT.with_name("replay.py")
ISSUED = Path(__file__).parent / "fixtures/fixed_site_covariance/issued-report.json"
ISSUED_SHA256 = "bc4de9b4d9287128457598a611dccafa4eba4af4bb9e201488af130a16d4f38f"
OWNERS = (
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/covariance_precision.py",
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/fixed_site_covariance.py",
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/publication.py",
)


def _json(value: Any) -> str:
    """Retain primitive kinds rather than equating Boolean and numeric values."""
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _numerical_evidence(report: dict[str, Any]) -> str:
    """Exclude only the explicitly requalified selected-owner receipt."""
    return _json({key: value for key, value in report.items() if key != "source_files"})


FRESH_ROUNDOFF_FIELDS = ("ppe_component_covariance", "total_covariance")


def _assert_fresh_replay(actual: dict[str, Any], expected: dict[str, Any]) -> None:
    """Allow at most two local binary64 ulps in two computed covariance matrices.

    The retained report and issued fixture still compare exactly. This separate
    fresh-execution check accommodates the observed Linux/macOS rounding in
    these matrices only; inputs, owner receipts, flags and all other fields
    retain their exact primitive types and values. Zero has no tolerance band.
    """
    assert _json(
        {
            key: value
            for key, value in actual.items()
            if key not in FRESH_ROUNDOFF_FIELDS
        }
    ) == _json(
        {
            key: value
            for key, value in expected.items()
            if key not in FRESH_ROUNDOFF_FIELDS
        }
    )
    for field in FRESH_ROUNDOFF_FIELDS:
        observed, retained = actual[field], expected[field]
        assert type(observed) is list and type(retained) is list
        assert len(observed) == len(retained)
        for row, reference in zip(observed, retained, strict=True):
            assert type(row) is list and type(reference) is list
            assert len(row) == len(reference)
            for value, wanted in zip(row, reference, strict=True):
                assert type(value) is float and type(wanted) is float
                assert math.isfinite(value) and math.isfinite(wanted)
                if wanted == 0.0:
                    assert _json(value) == _json(wanted)
                else:
                    assert abs(value - wanted) <= 2 * math.ulp(wanted)


def test_current_replay_preserves_every_issued_field_except_selected_owners() -> None:
    issued = ISSUED.read_bytes()
    assert len(issued) == 3437
    assert hashlib.sha256(issued).hexdigest() == ISSUED_SHA256
    historical = json.loads(issued)
    current = json.loads((ROOT / REPORT).read_bytes())
    assert _numerical_evidence(current) == _numerical_evidence(historical)
    producer = runpy.run_path(str(ROOT / REPLAY))
    _assert_fresh_replay(producer["replay"](ROOT), current)
    assert current["source_files"] == [
        {
            "path": name,
            "bytes": len((ROOT / name).read_bytes()),
            "sha256": hashlib.sha256((ROOT / name).read_bytes()).hexdigest(),
        }
        for name in OWNERS
    ]
    changed = deepcopy(current)
    changed["counts"][0][0] = True
    assert _numerical_evidence(changed) != _numerical_evidence(historical)
    changed = deepcopy(current)
    changed["source_r_parity_claimed"] = 0
    assert _numerical_evidence(changed) != _numerical_evidence(historical)


@pytest.mark.parametrize("field", FRESH_ROUNDOFF_FIELDS)
@pytest.mark.parametrize("steps", (1, 2))
@pytest.mark.parametrize("direction", (-math.inf, math.inf))
def test_fresh_covariance_accepts_only_local_two_ulp_roundoff(
    field: str, steps: int, direction: float
) -> None:
    retained = json.loads((ROOT / REPORT).read_bytes())
    fresh = deepcopy(retained)
    for _ in range(steps):
        fresh[field][2][1] = math.nextafter(fresh[field][2][1], direction)
    _assert_fresh_replay(fresh, retained)


@pytest.mark.parametrize("field", FRESH_ROUNDOFF_FIELDS)
@pytest.mark.parametrize(
    "damage", ("third_ulp", "material", "nan", "infinite", "boolean", "integer")
)
def test_fresh_covariance_refuses_changes_outside_roundoff(
    field: str, damage: str
) -> None:
    retained = json.loads((ROOT / REPORT).read_bytes())
    fresh = deepcopy(retained)
    value = fresh[field][2][1]
    if damage == "third_ulp":
        for _ in range(3):
            value = math.nextafter(value, math.inf)
    else:
        value = {
            "material": value * (1 + 1e-9),
            "nan": math.nan,
            "infinite": math.inf,
            "boolean": False,
            "integer": 0,
        }[damage]
    fresh[field][2][1] = value
    with pytest.raises(AssertionError):
        _assert_fresh_replay(fresh, retained)


@pytest.mark.parametrize("magnitude", (0.0, 1e-250))
def test_fresh_covariance_roundoff_has_no_absolute_floor(magnitude: float) -> None:
    retained = json.loads((ROOT / REPORT).read_bytes())
    retained["total_covariance"][2][1] = magnitude
    fresh = deepcopy(retained)
    fresh["total_covariance"][2][1] = (
        math.nextafter(0.0, math.inf) if magnitude == 0.0 else 2 * magnitude
    )
    with pytest.raises(AssertionError):
        _assert_fresh_replay(fresh, retained)


@pytest.mark.parametrize(
    "damage", ("ppe", "counts", "owner", "flag", "measurement", "cover")
)
def test_fresh_replay_keeps_inputs_receipts_and_other_outputs_exact(
    damage: str,
) -> None:
    retained = json.loads((ROOT / REPORT).read_bytes())
    fresh = deepcopy(retained)
    if damage == "ppe":
        fresh["ppe"][0] = math.nextafter(fresh["ppe"][0], math.inf)
    elif damage == "counts":
        fresh["counts"][0][0] += 1
    elif damage == "owner":
        fresh["source_files"][0]["sha256"] = "0" * 64
    elif damage == "flag":
        fresh["source_r_parity_claimed"] = 0
    elif damage == "measurement":
        fresh["taxon_measured"][0][0] = 1
    else:
        fresh["cover"][0] = math.nextafter(fresh["cover"][0], math.inf)
    with pytest.raises(AssertionError):
        _assert_fresh_replay(fresh, retained)


def test_actual_current_registered_evidence_pins_remain_valid() -> None:
    routes = load_routes()
    qualified = [route for route in routes.values() if route.qualification is not None]
    assert qualified
    for route in qualified:
        assert route.qualification is not None
        validate_evidence(ROOT, route.qualification, portal=False)


def test_full_portal_accepts_current_evidence_and_refuses_changed_report(
    tmp_path: Path,
) -> None:
    report_tree = tmp_path / "report"
    shutil.copytree(ROOT / "docs/report", report_tree)
    products = publish_report_portal(report_tree)
    assert products["report_surface_registry_json"] == "report_surface_registry.json"
    reader = report_tree / "method-certification/fixed-site-covariance/README.md"
    current = report_tree / "method-certification/fixed-site-covariance/report.json"
    assert hashlib.sha256(current.read_bytes()).hexdigest() in reader.read_text()
    before = {
        path.relative_to(report_tree): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in report_tree.rglob("*")
        if path.is_file()
    }
    current.write_bytes(current.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Scientific qualification evidence changed"):
        publish_report_portal(report_tree)
    assert set(before) == {
        path.relative_to(report_tree)
        for path in report_tree.rglob("*")
        if path.is_file()
    }
    assert all(
        relative == REPORT.relative_to("docs/report")
        or hashlib.sha256((report_tree / relative).read_bytes()).hexdigest() == wanted
        for relative, wanted in before.items()
    )
