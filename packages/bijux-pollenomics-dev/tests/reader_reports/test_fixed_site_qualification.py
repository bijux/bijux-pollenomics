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
    render_publication_route,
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
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/covariance.py",
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/publication.py",
)


def _json(value: Any) -> str:
    """Retain primitive kinds rather than equating Boolean and numeric values."""
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _numerical_evidence(report: dict[str, Any]) -> str:
    """Exclude only the explicitly requalified selected-owner receipt."""
    return _json({key: value for key, value in report.items() if key != "source_files"})


FRESH_ROUNDOFF_FIELDS = (
    "counting_covariance",
    "ppe_component_covariance",
    "total_covariance",
)
ISSUED_ROUNDOFF_FIELDS = ("counting_covariance", "total_covariance")
COUNTING_ERROR = "standard_error_without_ppe_uncertainty"


def _assert_roundoff_values(observed: Any, retained: Any, maximum_ulps: int) -> None:
    assert type(observed) is list and type(retained) is list
    assert len(observed) == len(retained)
    for value, wanted in zip(observed, retained, strict=True):
        assert type(value) is float and type(wanted) is float
        assert math.isfinite(value) and math.isfinite(wanted)
        if wanted == 0.0:
            assert _json(value) == _json(wanted)
        else:
            assert abs(value - wanted) <= maximum_ulps * math.ulp(wanted)


def _assert_replay(
    actual: dict[str, Any],
    expected: dict[str, Any],
    matrix_fields: tuple[str, ...],
    maximum_ulps: int,
    *,
    issued: bool,
) -> None:
    excluded = {*matrix_fields, COUNTING_ERROR}
    if issued:
        excluded.add("source_files")
    assert _json(
        {key: value for key, value in actual.items() if key not in excluded}
    ) == (_json({key: value for key, value in expected.items() if key not in excluded}))
    for field in matrix_fields:
        observed, retained = actual[field], expected[field]
        assert type(observed) is list and type(retained) is list
        assert len(observed) == len(retained)
        for row, reference in zip(observed, retained, strict=True):
            _assert_roundoff_values(row, reference, maximum_ulps)
    _assert_roundoff_values(
        actual[COUNTING_ERROR], expected[COUNTING_ERROR], maximum_ulps
    )


def _assert_fresh_replay(actual: dict[str, Any], expected: dict[str, Any]) -> None:
    """Allow at most two local binary64 ulps in computed replay fields."""
    _assert_replay(actual, expected, FRESH_ROUNDOFF_FIELDS, 2, issued=False)


def test_current_replay_preserves_issued_inputs_and_bounds_changed_covariance() -> None:
    issued = ISSUED.read_bytes()
    assert len(issued) == 3437
    assert hashlib.sha256(issued).hexdigest() == ISSUED_SHA256
    historical = json.loads(issued)
    current = json.loads((ROOT / REPORT).read_bytes())
    _assert_replay(current, historical, ISSUED_ROUNDOFF_FIELDS, 1, issued=True)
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


def test_count_only_standard_error_has_a_local_replay_allowance() -> None:
    current = json.loads((ROOT / REPORT).read_bytes())
    fresh = deepcopy(current)
    for _ in range(2):
        fresh[COUNTING_ERROR][2] = math.nextafter(fresh[COUNTING_ERROR][2], math.inf)
    _assert_fresh_replay(fresh, current)
    fresh[COUNTING_ERROR][2] = math.nextafter(fresh[COUNTING_ERROR][2], math.inf)
    with pytest.raises(AssertionError):
        _assert_fresh_replay(fresh, current)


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


def test_retained_fixed_site_reader_matches_verified_route_owner() -> None:
    reader = REPORT.with_name("README.md")
    raw = (ROOT / reader).read_bytes()
    route = load_routes()[reader.as_posix()]
    assert route.qualification is not None
    expected = render_publication_route(ROOT, raw, route, portal=False)
    assert raw == expected
    evidence_hash = hashlib.sha256((ROOT / REPORT).read_bytes()).hexdigest().encode()
    assert evidence_hash in raw
    stale = raw.replace(evidence_hash, b"0" * 64)
    assert stale != raw
    assert render_publication_route(ROOT, stale, route, portal=False) == raw
