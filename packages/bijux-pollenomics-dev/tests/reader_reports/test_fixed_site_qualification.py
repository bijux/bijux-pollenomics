"""Bind the current constructed report without replacing issued evidence."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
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


def test_current_replay_preserves_every_issued_field_except_selected_owners() -> None:
    issued = ISSUED.read_bytes()
    assert len(issued) == 3437
    assert hashlib.sha256(issued).hexdigest() == ISSUED_SHA256
    historical = json.loads(issued)
    current = json.loads((ROOT / REPORT).read_bytes())
    assert _numerical_evidence(current) == _numerical_evidence(historical)
    producer = runpy.run_path(str(ROOT / REPLAY))
    assert _json(producer["replay"](ROOT)) == _json(current)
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
