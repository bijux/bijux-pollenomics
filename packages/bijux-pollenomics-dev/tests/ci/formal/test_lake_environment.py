"""Exercise secret-safe Lake environment and selected executable checks."""

import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.ci.formal.lake_environment import lake_environment


@pytest.fixture
def selected(tmp_path: Path) -> tuple[Path, str, dict[str, str]]:
    binary = tmp_path / "toolchain/bin/lean"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"pinned")
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    environment = {
        "PATH": "/pinned/bin",
        "LEAN_PATH": "/build/lib",
        "LEAN_SYSROOT": str(binary.parent.parent),
        "TOKEN": "private",
    }
    return binary, digest, environment


def test_environment_is_captured_from_lake(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    selected: tuple[Path, str, dict[str, str]],
) -> None:
    binary, digest, environment = selected
    calls = []

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0, json.dumps(environment), "")

    monkeypatch.setattr(subprocess, "run", run)
    assert lake_environment(tmp_path, binary, digest) == environment
    assert calls[0][0][:2] == ["lake", "env"] and "-I" in calls[0][0]
    assert calls[0][1]["cwd"] == tmp_path


@pytest.mark.parametrize(
    "output", ["broken private", "[]", '{"PATH": 4}', '{"A=B":"x"}', '{"A":"\\u0000"}']
)
def test_invalid_environment_is_refused_without_leaking_values(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    selected: tuple[Path, str, dict[str, str]],
    output: str,
) -> None:
    binary, digest, _ = selected
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, 0, output, ""),
    )
    with pytest.raises(ValueError, match="Invalid Lake environment") as error:
        lake_environment(tmp_path, binary, digest)
    assert "private" not in str(error.value)


def test_failed_environment_process_does_not_expose_output(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    selected: tuple[Path, str, dict[str, str]],
) -> None:
    binary, digest, _ = selected
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command, 1, "secret", "secret"
        ),
    )
    with pytest.raises(ValueError, match="Unable to obtain") as error:
        lake_environment(tmp_path, binary, digest)
    assert "secret" not in str(error.value)


def test_toolchain_drift_is_refused(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    selected: tuple[Path, str, dict[str, str]],
) -> None:
    binary, digest, environment = selected
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command, 0, json.dumps(environment), ""
        ),
    )
    environment["LEAN_SYSROOT"] = str(tmp_path / "other")
    with pytest.raises(ValueError, match="different Lean toolchain"):
        lake_environment(tmp_path, binary, digest)
    environment["LEAN_SYSROOT"] = str(binary.parent.parent)
    binary.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="executable changed"):
        lake_environment(tmp_path, binary, digest)


def test_incomplete_environment_is_refused(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    selected: tuple[Path, str, dict[str, str]],
) -> None:
    binary, digest, environment = selected
    del environment["LEAN_PATH"]
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command, 0, json.dumps(environment), ""
        ),
    )
    with pytest.raises(ValueError, match="Incomplete Lake environment"):
        lake_environment(tmp_path, binary, digest)


@pytest.mark.parametrize("changed", [False, True])
def test_reachability_checks_environment_before_and_after(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, changed: bool
) -> None:
    from bijux_pollenomics_dev.ci.formal import gate
    from bijux_pollenomics_dev.ci.formal import lake_environment as owner

    (tmp_path / "lakefile.toml").write_text(
        'name = "Pollenomics"\ndefaultTargets = ["Pollenomics"]\nlean_exe = []\n'
    )
    (tmp_path / "Pollenomics.lean").touch()
    (tmp_path / "Pollenomics").mkdir()
    compiled = tmp_path / ".lake/build/lib/lean/Pollenomics.olean"
    compiled.parent.mkdir(parents=True)
    compiled.touch()
    selected = {
        "executables": {"lean": {"path": "/pinned/bin/lean", "sha256": "digest"}}
    }
    monkeypatch.setattr(gate, "toolchain_identity", lambda _build: selected)
    environments = iter([{"PATH": "first"}, {"PATH": "second" if changed else "first"}])
    monkeypatch.setattr(owner, "lake_environment", lambda *_args: next(environments))
    calls = []

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(subprocess, "run", run)
    if changed:
        with pytest.raises(ValueError, match="environment changed"):
            gate.validate_module_reachability(tmp_path)
    else:
        gate.validate_module_reachability(tmp_path)
    assert calls[0][0] == ["/pinned/bin/lean", "--deps", "Pollenomics.lean"]
    assert calls[0][1]["env"] == {"PATH": "first"}
