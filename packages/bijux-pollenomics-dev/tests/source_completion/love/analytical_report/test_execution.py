"""Actual packaged-input and output-custody controls for analytical LOVE."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import ModuleType
from typing import Any

import pytest

from bijux_pollenomics.core.filesystem import OwnedTreeWriter
from bijux_pollenomics_dev.source_completion.love.analytical_report import (
    computation,
    publication,
)
from bijux_pollenomics_dev.source_completion.love.analytical_report.custody import (
    ExecutionCapture,
    runtime_bytes,
)
from bijux_pollenomics_dev.source_completion.love.analytical_report.reading import (
    read_report,
)
import bijux_pollenomics_lra

ROOT = Path(__file__).absolute().parents[6]
MODULE = "bijux_pollenomics_dev.source_completion.love.analytical_report"
ENGINE = Path(str(bijux_pollenomics_lra.__file__)).parent


def copied_engine(root: Path) -> Path:
    target = root / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra"
    shutil.copytree(ENGINE, target, ignore=shutil.ignore_patterns("__pycache__"))
    return target


def run(
    root: Path | None,
    output: Path,
    *,
    engine: Path | None = None,
    code: str | None = None,
) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    paths = [
        str(ROOT / "packages/bijux-pollenomics-dev/src"),
        str(ROOT / "packages/bijux-pollenomics/src"),
        str(engine.parent if engine else ENGINE.parent),
    ]
    environment.update(PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=os.pathsep.join(paths))
    if code is None:
        argv = [sys.executable, "-B", "-m", MODULE, "--output", str(output)]
        if root is not None:
            argv.extend(["--repository", str(root)])
    else:
        argv = [sys.executable, "-B", "-c", code]
    return subprocess.run(
        argv,
        cwd=output.parent,
        env=environment,
        text=True,
        capture_output=True,
        timeout=120,
        check=False,
    )


def test_actual_aligned_original_changed_and_crossed_roots(tmp_path: Path) -> None:
    original = run(ROOT, tmp_path / "original")
    assert original.returncode == 0, original.stderr
    original_report = read_report(
        tmp_path / "original", expected_manifest_sha256=original.stdout.strip()
    )
    changed_root = tmp_path / "declared"
    engine = copied_engine(changed_root)
    resource = engine / "resources/data/LOVEexamplePollen.json"
    data = json.loads(resource.read_bytes())
    data["LOVEexamplePollen"]["data"][0][0] = 60.0
    resource.write_text(json.dumps(data), encoding="utf-8")
    changed = run(changed_root, tmp_path / "changed", engine=engine)
    assert changed.returncode == 0, changed.stderr
    changed_report = read_report(
        tmp_path / "changed", expected_manifest_sha256=changed.stdout.strip()
    )
    assert original_report["ring_cover_sha256"] != changed_report["ring_cover_sha256"]
    key = "resources/data/LOVEexamplePollen.json"
    assert (
        original_report["execution"]["engine_files"][key]
        != changed_report["execution"]["engine_files"][key]
    )
    assert (original_report["negative_cells"], original_report["above_one_cells"]) == (
        16,
        6,
    )
    assert (changed_report["negative_cells"], changed_report["above_one_cells"]) == (
        14,
        5,
    )
    crossed = run(changed_root, tmp_path / "crossed")
    assert (
        crossed.returncode != 0 and "differs from executed LRA origin" in crossed.stderr
    )
    assert not (tmp_path / "crossed").exists()


def test_installed_mode_outside_repository_and_cold_warm_identity(
    tmp_path: Path,
) -> None:
    first = run(None, tmp_path / "cold")
    second = run(None, tmp_path / "warm")
    assert first.returncode == second.returncode == 0, first.stderr + second.stderr
    assert first.stdout == second.stdout
    assert (tmp_path / "cold/report.json").read_bytes() == (
        tmp_path / "warm/report.json"
    ).read_bytes()
    assert (
        json.loads((tmp_path / "cold/report.json").read_bytes())["execution"]["mode"]
        == "installed"
    )


@pytest.mark.parametrize("change", ["helper", "resource", "protocol"])
def test_source_or_configuration_change_during_actual_solver_refuses(
    tmp_path: Path, change: str
) -> None:
    root = tmp_path / "declared"
    engine = copied_engine(root)
    target = engine / (
        "reconstruction/inputs.py"
        if change == "helper"
        else "resources/data/LOVEexampleParams.json"
    )
    code = f"""
import sys
from pathlib import Path
from {MODULE} import publication, computation
fired = False
def trace(frame, event, argument):
    global fired
    if not fired and event == 'call' and frame.f_code.co_name == 'LOVEr':
        fired = True
        if {change!r} == 'protocol':
            computation.PROTOCOL['rings'] = 11
        else:
            p = Path({str(target)!r})
            p.write_bytes(p.read_bytes() + bytes([10]))
    return trace
sys.settrace(trace)
try:
    publication.publish_report(Path({str(tmp_path / "refused")!r}), repository=Path({str(root)!r}))
except ValueError as error:
    assert fired
    print(type(error).__name__, str(error))
else:
    raise AssertionError('Changed executed input was published')
"""
    result = run(root, tmp_path / "refused", engine=engine, code=code)
    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "refused").exists()


def test_participating_helper_substitution_and_unrelated_exclusion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    capture = ExecutionCapture.capture(ROOT)
    unrelated = ModuleType("bijux_pollenomics_dev.unrelated_diagnostic")
    vars(unrelated)["value"] = 1
    monkeypatch.setitem(sys.modules, unrelated.__name__, unrelated)
    vars(unrelated)["value"] = 2
    excluded_file = tmp_path / "unrelated.py"
    excluded_file.write_text("unrelated = 2\n")
    capture.check()
    monkeypatch.setattr(computation, "LOVEr", lambda *args, **kwargs: {})
    with pytest.raises(ValueError):
        capture.check()
    # The false defining-module claim cannot turn a foreign function into the
    # source-defined numerical entry point before initial capture, either.
    vars(computation)[
        "LOVEr"
    ].__module__ = "bijux_pollenomics_lra.reconstruction.analytical"
    with pytest.raises(ValueError):
        ExecutionCapture.capture(ROOT)
    assert not (tmp_path / "absent").exists()


def test_interrupted_serialization_and_occupied_destination_preserve_prior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    accepted = tmp_path / "accepted"
    pin = publication.publish_report(accepted, repository=ROOT)
    before = {p.name: p.read_bytes() for p in accepted.iterdir()}
    with pytest.raises(FileExistsError):
        publication.publish_report(accepted, repository=ROOT)
    assert before == {p.name: p.read_bytes() for p in accepted.iterdir()}

    def interrupt(frame: Any, event: str, argument: Any) -> Any:
        if (
            event == "call"
            and frame.f_code.co_name == "write_bytes"
            and frame.f_locals.get("relative") == "report.json"
        ):
            raise KeyboardInterrupt("controlled interrupted publication")
        return interrupt

    sys.settrace(interrupt)
    try:
        with pytest.raises(KeyboardInterrupt):
            publication.publish_report(tmp_path / "interrupted", repository=ROOT)
    finally:
        sys.settrace(None)
    pending = list(tmp_path.glob(".interrupted.pending-*"))
    assert len(pending) == 1 and not (pending[0] / "manifest.json").exists()
    assert not (tmp_path / "interrupted").exists()
    assert read_report(accepted, expected_manifest_sha256=pin)
    assert before == {p.name: p.read_bytes() for p in accepted.iterdir()}


@pytest.mark.parametrize("member", ["report.json", "ring-cover.csv", "manifest.json"])
def test_changed_evidence_refuses_actual_reader(tmp_path: Path, member: str) -> None:
    destination = tmp_path / "accepted"
    pin = publication.publish_report(destination, repository=ROOT)
    path = destination / member
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        read_report(destination, expected_manifest_sha256=pin)


def test_runtime_hardlink_allowed_but_symlink_and_nonregular_refused(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.py"
    source.write_bytes(b"runtime = True\n")
    linked = tmp_path / "linked.py"
    os.link(source, linked)
    assert runtime_bytes(linked) == source.read_bytes()
    alias = tmp_path / "alias.py"
    alias.symlink_to(source)
    with pytest.raises(ValueError):
        runtime_bytes(alias)
    with pytest.raises(ValueError):
        runtime_bytes(tmp_path)


def test_issued_negative_diagnostics_remain_exact_and_distinct() -> None:
    issued = ROOT / "reports/science/analytical-love-ring-sensitivity/ring-cover.csv"
    assert (
        hashlib.sha256(issued.read_bytes()).hexdigest()
        == "714fdd94f40ca8c4b90f23b290190754bc5f2d82ede22395b871f2384910442e"
    )
    negative = (
        ROOT
        / "docs/report/pollen-reconstruction/author-lra-constrained/analytical-diagnostics/report.json"
    )
    raw = negative.read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "401e1bba84d70fe950269ce251742191b36522612faf84a559d180eb40aa9c36"
    )
    report = json.loads(raw)
    assert len(report["ring_dispositions"]) == 78 and len(report["request_joins"]) == 39
    assert all(row["negative_taxon_count"] > 0 for row in report["ring_dispositions"])


@pytest.mark.parametrize("key,value", [("rings", 10.0), ("stochastic", 0)])
def test_protocol_primitive_kind_is_not_coerced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str, value: object
) -> None:
    monkeypatch.setitem(vars(computation)["PROTOCOL"], key, value)
    with pytest.raises(ValueError, match="protocol changed"):
        publication.publish_report(tmp_path / "refused", repository=ROOT)
    assert not (tmp_path / "refused").exists()


def test_runtime_mutation_during_read_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "runtime.py"
    path.write_bytes(b"first = True\n")
    original = os.read
    changed = False

    def mutate(fd: int, size: int) -> bytes:
        nonlocal changed
        raw = original(fd, size)
        if not changed:
            changed = True
            path.write_bytes(b"changed = False\n")
        return raw

    monkeypatch.setattr(os, "read", mutate)
    with pytest.raises(ValueError, match="changed while reading"):
        runtime_bytes(path)


@pytest.mark.parametrize("name", ["LOVEr", "_decode"])
def test_foreign_wrapper_before_initial_capture_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    original = vars(computation)[name]

    def foreign(*args: Any, **kwargs: Any) -> Any:
        return original(*args, **kwargs)

    assert not foreign.__module__.startswith("bijux_pollenomics")
    monkeypatch.setattr(computation, name, foreign)
    with pytest.raises(ValueError, match="Source-declared"):
        publication.publish_report(tmp_path / "refused", repository=ROOT)
    assert not (tmp_path / "refused").exists()


def test_foreign_writer_class_before_initial_capture_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class ForeignWriter(OwnedTreeWriter):
        pass

    monkeypatch.setattr(publication, "OwnedTreeWriter", ForeignWriter)
    with pytest.raises(ValueError, match="Source-declared"):
        publication.publish_report(tmp_path / "refused", repository=ROOT)
    assert not (tmp_path / "refused").exists()


@pytest.mark.parametrize("name", ["_lov_arrays", "_prepare_inputs"])
def test_internal_foreign_helper_before_initial_capture_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    from bijux_pollenomics_lra.reconstruction import analytical

    original = getattr(analytical, name)

    def foreign(*args: Any, **kwargs: Any) -> Any:
        return original(*args, **kwargs)

    monkeypatch.setattr(analytical, name, foreign)
    with pytest.raises(ValueError, match="Source-declared"):
        publication.publish_report(tmp_path / "refused", repository=ROOT)
    assert not (tmp_path / "refused").exists()
