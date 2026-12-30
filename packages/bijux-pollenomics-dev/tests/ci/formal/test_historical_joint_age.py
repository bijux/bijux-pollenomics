"""Exercise the historical source boundary and its result accounting."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
import subprocess
import tarfile

import pytest

from bijux_pollenomics_dev.ci.formal import historical_joint_age as custody


def small_source(monkeypatch: pytest.MonkeyPatch, root: Path) -> None:
    path = root / "source" / "item.py"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"source\n")
    name = b"source/item.py"
    digest = hashlib.sha256(
        len(name).to_bytes(4, "big")
        + name
        + (7).to_bytes(8, "big")
        + hashlib.sha256(b"source\n").digest()
    ).hexdigest()
    monkeypatch.setattr(custody, "PATHS", ("source",))
    monkeypatch.setattr(custody, "FILE_COUNT", 1)
    monkeypatch.setattr(custody, "TOTAL_BYTES", 7)
    monkeypatch.setattr(custody, "CONTENT_SHA256", digest)


def test_content_identity_rejects_changes_extras_and_links(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    small_source(monkeypatch, tmp_path)
    custody.verify(tmp_path)
    item = tmp_path / "source" / "item.py"
    item.write_bytes(b"changed")
    with pytest.raises(ValueError, match="identity"):
        custody.verify(tmp_path)
    item.write_bytes(b"source\n")
    (tmp_path / "sitecustomize.py").write_text("pass")
    with pytest.raises(ValueError, match="unexpected"):
        custody.verify(tmp_path)
    (tmp_path / "sitecustomize.py").unlink()
    item.unlink()
    item.symlink_to(tmp_path / "outside")
    with pytest.raises(ValueError, match="link"):
        custody.verify(tmp_path)


def test_archive_rejects_escaping_paths(tmp_path: Path) -> None:
    archive = tmp_path / "source.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        item = tarfile.TarInfo("../escape")
        item.size = 1
        tar.addfile(item, io.BytesIO(b"x"))
    with pytest.raises(ValueError, match="unsafe"):
        custody.extract(archive, tmp_path / "source")
    assert not (tmp_path / "escape").exists()


def test_skip_is_not_reported_as_a_passing_historical_test(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    artifacts = tmp_path / "artifacts"
    root = artifacts / "source"
    root.mkdir(parents=True)
    monkeypatch.setenv("BIJUX_LRA_HISTORICAL_ROOT", str(root))
    monkeypatch.setattr(custody, "verify", lambda _: None)
    monkeypatch.setattr(custody, "_check_owner", lambda _: None)

    def run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        del kwargs
        report = Path(
            next(arg.split("=", 1)[1] for arg in args if arg.startswith("--junitxml="))
        )
        report.write_text(
            '<testsuite><testcase name="test_sample"><skipped/></testcase></testsuite>'
        )
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(custody.subprocess, "run", run)
    with pytest.raises(AssertionError, match="skipped"):
        custody.run_test("test_sample", tmp_path)


def test_hosted_formal_routes_require_the_historical_artifact() -> None:
    import yaml

    root = Path(__file__).resolve().parents[5]
    workflow = yaml.safe_load(
        (root / ".github/workflows/lra-exact-inputs.yml").read_text()
    )
    jobs = workflow["jobs"]
    for name in ("consumer-shards", "packed-consumer-shards", "serial-reference"):
        job = jobs[name]
        assert "historical-joint-age-source" in job["needs"]
        assert "BIJUX_LRA_HISTORICAL_ROOT" in job["env"]
        steps = job["steps"]
        download = next(
            i
            for i, step in enumerate(steps)
            if step.get("with", {}).get("name") == "historical-joint-age-source"
        )
        restore = next(
            i
            for i, step in enumerate(steps)
            if "historical_joint_age extract" in step.get("run", "")
        )
        consume = next(
            i for i, step in enumerate(steps) if "gate consumer" in step.get("run", "")
        )
        assert download < restore < consume


def test_archive_rejects_modified_content(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original = tmp_path / "original"
    original.mkdir()
    small_source(monkeypatch, original)
    archive = tmp_path / "source.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        item = tarfile.TarInfo("source/item.py")
        item.size = 7
        tar.addfile(item, io.BytesIO(b"changed"))
    with pytest.raises(ValueError, match="identity"):
        custody.extract(archive, tmp_path / "restored")


def test_archive_refuses_symlink_members(tmp_path: Path) -> None:
    archive = tmp_path / "source.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        item = tarfile.TarInfo("packages/bijux-pollenomics/src/linked")
        item.type = tarfile.SYMTYPE
        item.linkname = "/outside"
        tar.addfile(item)
    with pytest.raises(ValueError, match="unsafe"):
        custody.extract(archive, tmp_path / "restored")


def test_local_cache_is_verified_before_reuse(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "artifacts" / "historical-joint-age-source-local"
    root.mkdir(parents=True)
    small_source(monkeypatch, root)
    assert custody._local_source(tmp_path) == root
    (root / "source" / "item.py").write_bytes(b"changed")
    with pytest.raises(ValueError, match="identity"):
        custody._local_source(tmp_path)


def test_failed_inner_test_is_not_reported_as_passing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "artifacts" / "source"
    root.mkdir(parents=True)
    monkeypatch.setenv("BIJUX_LRA_HISTORICAL_ROOT", str(root))
    monkeypatch.setattr(custody, "verify", lambda _: None)
    monkeypatch.setattr(custody, "_check_owner", lambda _: None)

    def run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        del kwargs
        return subprocess.CompletedProcess(args, 1, "actual historical failure", "")

    monkeypatch.setattr(custody.subprocess, "run", run)
    with pytest.raises(AssertionError, match="actual historical failure"):
        custody.run_test("test_sample", tmp_path)


def test_child_observer_requires_the_actual_checker_launch(tmp_path: Path) -> None:
    import os
    import sys

    source = tmp_path / "test_probe.py"
    source.write_text(
        'import os, subprocess\ndef test_probe():\n    subprocess.run([os.environ["BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER"], "-c", "pass"], check=True)\n'
    )
    receipt = tmp_path / "observation.json"
    plugin_root = Path(custody.__file__).parent
    checker = str(Path(sys.executable).resolve())
    env = dict(
        os.environ,
        PYTHONPATH=str(plugin_root),
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER=checker,
        BIJUX_HISTORICAL_CHECKER_TEST="test_probe",
        BIJUX_HISTORICAL_CHECKER_RECEIPT=str(receipt),
    )
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-c",
        os.devnull,
        "--noconftest",
        "-p",
        "no:cacheprovider",
        "-p",
        "historical_checker_plugin",
        str(source),
    ]
    passed = subprocess.run(
        command, env=env, text=True, capture_output=True, check=False
    )
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert receipt.is_file()
    receipt.unlink()
    source.write_text("def test_probe():\n    pass\n")
    absent = subprocess.run(
        command, env=env, text=True, capture_output=True, check=False
    )
    assert absent.returncode != 0
    assert not receipt.exists()
    env["BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER"] = str(tmp_path / "missing-checker")
    source.write_text(
        'import os, subprocess\ndef test_probe():\n    try:\n        subprocess.run([os.environ["BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER"]])\n    except FileNotFoundError:\n        pass\n'
    )
    failed_launch = subprocess.run(
        command, env=env, text=True, capture_output=True, check=False
    )
    assert failed_launch.returncode != 0
    assert not receipt.exists()
    source.write_text(
        'import os, sys\ndef test_probe():\n    sys.audit("subprocess.Popen", os.environ["BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER"], [], None, None)\n'
    )
    forged_event = subprocess.run(
        command, env=env, text=True, capture_output=True, check=False
    )
    assert forged_event.returncode != 0
    assert not receipt.exists()


def test_missing_checker_observation_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "artifacts" / "source"
    root.mkdir(parents=True)
    monkeypatch.setenv("BIJUX_LRA_HISTORICAL_ROOT", str(root))
    monkeypatch.setenv(
        "BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER", str(Path("/bin/echo").resolve())
    )
    monkeypatch.setattr(custody, "verify", lambda _: None)
    monkeypatch.setattr(custody, "_check_owner", lambda _: None)
    name = "test_synthetic_source_joint_scenarios_with_compiled_checker"

    def run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        del kwargs
        report = Path(
            next(arg.split("=", 1)[1] for arg in args if arg.startswith("--junitxml="))
        )
        report.write_text(f'<testsuite><testcase name="{name}"/></testsuite>')
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(custody.subprocess, "run", run)
    with pytest.raises(AssertionError, match="observation is missing"):
        custody.run_test(name, tmp_path)


def test_tampered_checker_observation_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "artifacts" / "source"
    root.mkdir(parents=True)
    monkeypatch.setenv("BIJUX_LRA_HISTORICAL_ROOT", str(root))
    monkeypatch.setenv(
        "BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER", str(Path("/bin/echo").resolve())
    )
    monkeypatch.setattr(custody, "verify", lambda _: None)
    monkeypatch.setattr(custody, "_check_owner", lambda _: None)
    name = "test_synthetic_source_joint_scenarios_with_compiled_checker"

    def run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        report = Path(
            next(arg.split("=", 1)[1] for arg in args if arg.startswith("--junitxml="))
        )
        report.write_text(f'<testsuite><testcase name="{name}"/></testsuite>')
        env = kwargs["env"]
        assert isinstance(env, dict)
        Path(env["BIJUX_HISTORICAL_CHECKER_RECEIPT"]).write_text(
            '{"direct_process_started": true}'
        )
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(custody.subprocess, "run", run)
    with pytest.raises(AssertionError, match="observation differs"):
        custody.run_test(name, tmp_path)


def test_foreign_custody_owner_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="another checkout"):
        custody.run_test("test_sample", tmp_path)
