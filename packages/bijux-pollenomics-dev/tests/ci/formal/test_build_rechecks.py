"""The build receipt requires both independent proof checks to finish."""

from pathlib import Path
import subprocess
from threading import Barrier, Event

import pytest

from bijux_pollenomics_dev.ci.formal import gate


@pytest.mark.parametrize("failed_check", [None, "reachability", "kernel"])
def test_build_waits_for_both_checks_before_publishing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failed_check: str | None
) -> None:
    (tmp_path / "lean-toolchain").write_text(gate.PIN)
    monkeypatch.setattr(gate, "validate_build_sources", lambda *_args: None)
    monkeypatch.setattr(gate, "_validate_lake_tree", lambda _build: None)
    monkeypatch.setattr(gate, "toolchain_identity", lambda _build: {"lean": "test"})
    built = Event()
    completed: list[str] = []
    published: list[str] = []
    rendezvous = Barrier(2, timeout=5)

    def check(name: str) -> None:
        assert built.is_set()
        rendezvous.wait()
        completed.append(name)
        if name == failed_check:
            raise ValueError(f"{name} failed")

    def fake_run(command: list[str], **_kwargs: object) -> None:
        if command == ["lake", "build"]:
            built.set()
        else:
            assert command == ["lake", "env", "leanchecker"]
            check("kernel")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(
        gate, "validate_module_reachability", lambda _build: check("reachability")
    )
    monkeypatch.setattr(
        gate, "_install_shared_runtime", lambda *_args: published.append("runtime")
    )
    monkeypatch.setattr(
        gate,
        "record_build_receipt",
        lambda *_args, **_kwargs: published.append("receipt"),
    )

    if failed_check is None:
        gate.run_build(tmp_path)
        assert published == ["runtime", "receipt"]
    else:
        with pytest.raises(ValueError, match=f"{failed_check} failed"):
            gate.run_build(tmp_path)
        assert published == []
        for name in (".formal-gate-build.json", ".formal-gate-audits.json"):
            assert (tmp_path / name).read_text() == '{"status":"running"}'
    assert sorted(completed) == ["kernel", "reachability"]
