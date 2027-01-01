"""Bind formal receipts to the toolchain selected for the build workspace."""

from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from bijux_pollenomics_dev.ci.formal import gate

ROOT = Path(__file__).resolve().parents[5]


def _toolchains(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    selector = tmp_path / "selected"
    for name in ("first", "second"):
        binary = tmp_path / name / "bin"
        binary.mkdir(parents=True)
        (binary / "lean").write_text(
            "#!/bin/sh\nprintf 'Lean (version 4.28.0, synthetic)\\n'\n"
        )
        (binary / "lake").write_text(f"lake executable {name}\n")
        (binary / "leanchecker").write_text(f"checker executable {name}\n")
        for item in binary.iterdir():
            item.chmod(0o755)
        runtime = tmp_path / name / "lib/lean" / gate._shared_runtime_name()
        runtime.parent.mkdir(parents=True)
        runtime.write_bytes(f"shared runtime {name}".encode())
    selector.write_text(str(tmp_path / "first"))
    proxies = tmp_path / "proxies"
    proxies.mkdir()
    proxy = proxies / "lake"
    proxy.write_text(
        f"#!{sys.executable}\n"
        "import os, pathlib, sys\n"
        f"root = pathlib.Path({str(selector)!r}).read_text().strip()\n"
        "assert sys.argv[1] == 'env'\n"
        "os.environ['LEAN_SYSROOT'] = root\n"
        "os.environ['PATH'] = root + '/bin:' + os.environ['PATH']\n"
        "os.execvpe(sys.argv[2], sys.argv[2:], os.environ)\n"
    )
    proxy.chmod(0o755)
    monkeypatch.setenv("PATH", str(proxies))
    return selector, proxy


def test_receipt_refuses_changed_selection_behind_unchanged_proxy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selector, proxy = _toolchains(tmp_path, monkeypatch)
    build = tmp_path / "build"
    shutil.copytree(ROOT / "formal", build, ignore=shutil.ignore_patterns(".lake"))
    output = build / ".lake/build/bin/checker"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"compiled")
    proxy_before = proxy.read_bytes()
    gate.record_build_receipt(ROOT / "formal", build)
    gate.validate_build_receipt(ROOT / "formal", build)
    selector.write_text(str(tmp_path / "second"))
    assert proxy.read_bytes() == proxy_before
    with pytest.raises(ValueError, match="build receipt"):
        gate.validate_build_receipt(ROOT / "formal", build)


def test_receipt_refuses_changed_dependency_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _toolchains(tmp_path, monkeypatch)
    build = tmp_path / "build"
    shutil.copytree(ROOT / "formal", build, ignore=shutil.ignore_patterns(".lake"))
    output = build / ".lake/build/bin/checker"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"compiled")
    gate.record_build_receipt(ROOT / "formal", build)
    original = gate._digest_file

    def changed(path: Path) -> str:
        if path.name == "dependency_graph.py":
            return "0" * 64
        return original(path)

    monkeypatch.setattr(gate, "_digest_file", changed)
    with pytest.raises(ValueError, match="build receipt"):
        gate.validate_build_receipt(ROOT / "formal", build)


def test_receipt_refuses_changed_shared_runtime(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _toolchains(tmp_path, monkeypatch)
    build = tmp_path / "build"
    shutil.copytree(ROOT / "formal", build, ignore=shutil.ignore_patterns(".lake"))
    output = build / ".lake/build/bin/checker"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"compiled")
    gate.record_build_receipt(ROOT / "formal", build)
    runtime = tmp_path / "first/lib/lean" / gate._shared_runtime_name()
    runtime.write_bytes(b"changed shared runtime")
    with pytest.raises(ValueError, match="build receipt"):
        gate.validate_build_receipt(ROOT / "formal", build)


def test_runtime_installation_binds_the_selected_toolchain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _toolchains(tmp_path, monkeypatch)
    build = tmp_path / "build"
    shutil.copytree(ROOT / "formal", build, ignore=shutil.ignore_patterns(".lake"))
    selected = gate.toolchain_identity(build)
    gate._install_shared_runtime(build, selected)
    copied = build / ".lake/build/lib/lean" / gate._shared_runtime_name()
    assert copied.read_bytes() == b"shared runtime first"
    gate.record_build_receipt(ROOT / "formal", build)
    copied.write_bytes(b"changed copy")
    with pytest.raises(ValueError, match="build receipt"):
        gate.validate_build_receipt(ROOT / "formal", build)
    source = tmp_path / "first/lib/lean" / gate._shared_runtime_name()
    source.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed before installation"):
        gate._install_shared_runtime(build, selected)


def test_consumers_use_only_the_receipt_bound_runtime_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    binaries = tmp_path / ".lake/build/bin"
    binaries.mkdir(parents=True)
    for name in gate.CHECKER_ENV.values():
        path = binaries / name
        path.write_bytes(b"checker")
        path.chmod(0o755)
    monkeypatch.setenv("LD_PRELOAD", "/untrusted/preload")
    monkeypatch.setenv("LD_LIBRARY_PATH", "/untrusted/linux")
    monkeypatch.setenv("DYLD_INSERT_LIBRARIES", "/untrusted/darwin")
    monkeypatch.setenv("DYLD_LIBRARY_PATH", "/untrusted/darwin")
    monkeypatch.setattr(gate, "validate_checker_ownership", lambda *_args: None)
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *_args: None)
    monkeypatch.setattr(subprocess, "run", lambda *_args, **_kwargs: None)
    environment = gate.prepare_consumer_environment(tmp_path)
    selected = "DYLD_LIBRARY_PATH" if sys.platform == "darwin" else "LD_LIBRARY_PATH"
    assert environment[selected] == str(tmp_path / ".lake/build/lib/lean")
    assert not any(
        key.startswith(("LD_", "DYLD_")) and key != selected for key in environment
    )


def test_toolchain_rejects_an_unexpected_pin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _toolchains(tmp_path, monkeypatch)
    (tmp_path / "lean-toolchain").write_text("leanprover/lean4:v4.27.0\n")
    with pytest.raises(ValueError, match="pin differs"):
        gate.toolchain_identity(tmp_path)


def test_toolchain_rejects_executable_outside_selected_sysroot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _toolchains(tmp_path, monkeypatch)
    (tmp_path / "lean-toolchain").write_text(gate.PIN + "\n")
    (tmp_path / "first/bin/leanchecker").unlink()
    outside = tmp_path / "outside"
    outside.write_text("unexpected checker")
    outside.chmod(0o755)
    (tmp_path / "first/bin/leanchecker").symlink_to(outside)
    with pytest.raises(ValueError, match="Unexpected toolchain executable"):
        gate.toolchain_identity(tmp_path)


def test_toolchain_rejects_unexpected_lean_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _toolchains(tmp_path, monkeypatch)
    (tmp_path / "lean-toolchain").write_text(gate.PIN + "\n")
    (tmp_path / "first/bin/lean").write_text(
        "#!/bin/sh\nprintf 'Lean (version 4.27.0, synthetic)\\n'\n"
    )
    with pytest.raises(ValueError, match="does not match the pinned version"):
        gate.toolchain_identity(tmp_path)


def test_receipt_does_not_record_toolchain_changed_after_build_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selector, _ = _toolchains(tmp_path, monkeypatch)
    build = tmp_path / "build"
    shutil.copytree(ROOT / "formal", build, ignore=shutil.ignore_patterns(".lake"))
    output = build / ".lake/build/bin/checker"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"compiled")
    checked = gate.toolchain_identity(build)
    receipt = build / ".formal-gate-build.json"
    receipt.write_text('{"status":"running"}')
    selector.write_text(str(tmp_path / "second"))
    with pytest.raises(ValueError, match="changed before the build receipt"):
        gate.record_build_receipt(ROOT / "formal", build, expected_toolchain=checked)
    assert receipt.read_text() == '{"status":"running"}'


@pytest.mark.parametrize("name", tuple(gate._REGISTRY_MODULES))
def test_receipt_refuses_changed_registry_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    _toolchains(tmp_path, monkeypatch)
    build = tmp_path / "build"
    shutil.copytree(ROOT / "formal", build, ignore=shutil.ignore_patterns(".lake"))
    output = build / ".lake/build/bin/checker"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"compiled")
    gate.record_build_receipt(ROOT / "formal", build)
    original = gate._digest_file

    def changed(path: Path) -> str:
        if path == gate._REGISTRY_DIRECTORY / name:
            return "0" * 64
        return original(path)

    monkeypatch.setattr(gate, "_digest_file", changed)
    with pytest.raises(ValueError, match="registry changed"):
        gate.validate_build_receipt(ROOT / "formal", build)


def test_receipt_refuses_registry_loaded_from_another_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.ci.formal import registry

    _toolchains(tmp_path, monkeypatch)
    build = tmp_path / "build"
    shutil.copytree(ROOT / "formal", build, ignore=shutil.ignore_patterns(".lake"))
    monkeypatch.setattr(registry, "__file__", str(tmp_path / "foreign/registry.py"))
    with pytest.raises(ValueError, match="registry.*another checkout"):
        gate.record_build_receipt(ROOT / "formal", build)


def test_receipt_refuses_changed_registry_before_first_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _toolchains(tmp_path, monkeypatch)
    build = tmp_path / "build"
    shutil.copytree(ROOT / "formal", build, ignore=shutil.ignore_patterns(".lake"))
    original = gate._digest_file

    def changed(path: Path) -> str:
        if path == gate._REGISTRY_DIRECTORY / "audits.py":
            return "0" * 64
        return original(path)

    monkeypatch.setattr(gate, "_digest_file", changed)
    with pytest.raises(ValueError, match="registry changed"):
        gate.record_build_receipt(ROOT / "formal", build)
    assert not (build / ".formal-gate-build.json").exists()


def test_receipt_refuses_unlisted_registry_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _toolchains(tmp_path, monkeypatch)
    build = tmp_path / "build"
    shutil.copytree(ROOT / "formal", build, ignore=shutil.ignore_patterns(".lake"))
    registry_dir = tmp_path / "registry"
    shutil.copytree(gate._REGISTRY_DIRECTORY, registry_dir)
    (registry_dir / "unexpected.py").write_text("# unexpected source\n")
    monkeypatch.setattr(gate, "_REGISTRY_DIRECTORY", registry_dir)
    with pytest.raises(ValueError, match="registry source inventory"):
        gate.record_build_receipt(ROOT / "formal", build)
