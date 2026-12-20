"""Test the maintained synthetic transport cases with the compiled checker."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity.transport import (
    inspect_transport,
)

ROOT = next(
    path for path in Path(__file__).resolve().parents if (path / "formal").is_dir()
)


def test_synthetic_transport_source_and_compiled_obstruction() -> None:
    executable = os.environ.get("BIJUX_LRA_SHARED_TRANSPORT_CHECKER")
    if not executable:
        pytest.skip("compiled shared transport checker not supplied")
    result = inspect_transport(ROOT, Path(executable))
    assert result.lower_error > 0
    assert len(result.single_fit_errors) == 2
    assert (
        result.single_fit_errors[0][0]
        < result.lower_error
        < result.single_fit_errors[0][1]
    )
    assert (
        result.single_fit_errors[1][1]
        < result.lower_error
        < result.single_fit_errors[1][0]
    )
    assert result.cross_ratio > 0 and len(result.checker_sha256) == 64


def test_compiled_transport_checker_refuses_nonobstruction() -> None:
    import json
    import subprocess

    executable = os.environ.get("BIJUX_LRA_SHARED_TRANSPORT_CHECKER")
    if not executable:
        pytest.skip("compiled shared transport checker not supplied")
    payload = {
        "n": 4,
        "d": 1,
        "scale": 10,
        "epsilon": 0,
        "t1x": 5,
        "t1y": 5,
        "t0x": 5,
        "t0y": 5,
    }

    def run(value: object) -> int:
        return subprocess.run(
            [str(Path(executable).resolve(strict=True))],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        ).returncode

    assert run(payload) == 0
    assert run({**payload, "n": 1}) != 0
    assert run({**payload, "epsilon": 5}) != 0
    assert run({**payload, "t1x": 11}) != 0
    assert run({**payload, "d": 0}) != 0
    assert run({**payload, "scale": -1}) != 0


def test_transport_refuses_wrong_loaded_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity import (
        transport,
    )

    executable = os.environ.get("BIJUX_LRA_SHARED_TRANSPORT_CHECKER")
    if not executable:
        pytest.skip("compiled shared transport checker not supplied")
    with monkeypatch.context() as changed:
        changed.setattr(transport, "dispersal_factor", lambda *_args: 1)
        with pytest.raises(ValueError, match="another checkout"):
            transport.inspect_transport(ROOT, Path(executable))

    def foreign_owner() -> dict[str, object]:
        return {}

    for name in ("build_known_landscape_report", "build_transport_matched_report"):
        with monkeypatch.context() as changed:
            changed.setattr(transport.reconstruction_challenge, name, foreign_owner)  # type: ignore[attr-defined]
            with pytest.raises(ValueError, match="another checkout"):
                transport.inspect_transport(ROOT, Path(executable))


def test_transport_refuses_nonfinite_and_changed_source_parameters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity import (
        transport,
    )

    executable = os.environ.get("BIJUX_LRA_SHARED_TRANSPORT_CHECKER")
    if not executable:
        pytest.skip("compiled shared transport checker not supplied")
    snapshots = transport._inputs(ROOT)
    report_path = next(iter(transport.PINS))
    saved = json.loads(snapshots[report_path])
    row = next(
        item for item in saved["cases"] if item["control"] == "transport_mismatch"
    )
    row["input_pollen_fraction"]["conifer"] = float("nan")
    bad = {**snapshots, report_path: json.dumps(saved).encode()}
    monkeypatch.setattr(transport, "_inputs", lambda _root: bad)
    with pytest.raises(ValueError, match="differs from retained"):
        transport.inspect_transport(ROOT, Path(executable))
    saved = json.loads(snapshots[report_path])
    row = next(
        item for item in saved["cases"] if item["control"] == "transport_mismatch"
    )
    row["source_case"]["assumed_ppe"]["conifer"] *= 2
    bad = {**snapshots, report_path: json.dumps(saved).encode()}
    with pytest.raises(ValueError, match="parameter identity"):
        transport.inspect_transport(ROOT, Path(executable))


def test_command_reports_explicit_source_scope() -> None:
    import json
    import subprocess
    import sys

    multiplier = os.environ.get("BIJUX_LRA_SHARED_PRODUCTIVITY_CHECKER")
    transport = os.environ.get("BIJUX_LRA_SHARED_TRANSPORT_CHECKER")
    if not multiplier or not transport:
        pytest.skip("compiled shared productivity and transport checkers not supplied")
    base = [
        sys.executable,
        "-m",
        "bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity",
        "--repository",
        str(ROOT),
        "--multiplier-checker",
        multiplier,
        "--transport-checker",
        transport,
    ]
    report = json.loads(
        subprocess.run(
            base, cwd=ROOT, capture_output=True, check=True, timeout=60
        ).stdout
    )
    assert report["source"]["status"] == "retained-report-only"
    assert set(report["source"]["panels"]) == {"Poaceae", "Ulmus"}
    selected = os.environ.get("BIJUX_SHARED_PANEL_SOURCE_ROOT")
    if selected:
        qualified = json.loads(
            subprocess.run(
                [*base, "--qualified-source-root", selected],
                cwd=ROOT,
                capture_output=True,
                check=True,
                timeout=60,
            ).stdout
        )
        assert qualified["source"]["status"] == "qualified-retained-account"
        assert set(qualified["source"]["result"]["weighted_panels"]) == {
            "Poaceae",
            "Ulmus",
        }
