"""Check packaged workspace metadata through a source distribution build."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tarfile
from zipfile import ZipFile


def test_sdist_wheel_resolves_members_without_checkout_and_refuses_missing_metadata(
    tmp_path: Path,
) -> None:
    repository = Path(__file__).resolve().parents[5]
    package = repository / "packages/bijux-pollenomics"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "build",
            "--no-isolation",
            "--outdir",
            str(tmp_path),
            str(package),
        ],
        cwd=repository,
        env={**os.environ, "TMPDIR": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    wheel = next(tmp_path.glob("*.whl"))
    script = (
        "import json,sys; from bijux_pollenomics.architecture import build_repository_architecture_contract; "
        "contract = build_repository_architecture_contract(); contracts = contract.package_split; "
        "members = [p.distribution_name for p in contracts]; "
        "roles = {p.distribution_name: p.responsibility for p in contracts}; "
        "assert roles['bijux-pollenomics'].startswith('canonical runtime'); "
        "assert roles['bijux-pollenomics-lra'].startswith('Governed REVEALS'); "
        "assert set(members) == {'bijux-pollenomics', 'bijux-pollenomics-dev', 'bijux-pollenomics-lra', 'pollenomics'}; "
        "assert not any(name.startswith('bijux_pollenomics_lra') for name in sys.modules); "
        "print(json.dumps(contract.as_dict(),sort_keys=True))"
    )

    def run(candidate: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-S", "-c", script],
            cwd=tmp_path,
            env={
                **os.environ,
                "PYTHONPATH": str(candidate),
                "PYTHONDONTWRITEBYTECODE": "1",
            },
            capture_output=True,
            text=True,
            check=False,
        )

    accepted = run(wheel)
    assert accepted.returncode == 0, accepted.stderr
    source_contract = run(package / "src")
    assert source_contract.returncode == 0, source_contract.stderr
    assert accepted.stdout == source_contract.stdout
    standalone = tmp_path / "standalone"
    installed = standalone / "src"
    installed.mkdir(parents=True)
    with ZipFile(wheel) as wheel_archive:
        wheel_archive.extractall(installed)
    assert run(installed).returncode == 0
    snapshot = standalone / "_workspace"
    snapshot.mkdir()
    missing = run(installed)
    assert missing.returncode != 0
    assert "workspace metadata is missing or symbolic" in missing.stderr
    marker = snapshot / "pyproject.toml"
    marker.symlink_to(snapshot / "absent")
    dangling = run(installed)
    assert dangling.returncode != 0
    assert "workspace metadata is missing or symbolic" in dangling.stderr
    marker.unlink()
    snapshot.rmdir()
    snapshot.symlink_to(standalone / "missing", target_is_directory=True)
    symbolic = run(installed)
    assert symbolic.returncode != 0
    assert "symbolic workspace snapshot" in symbolic.stderr
    damaged = tmp_path / "damaged.whl"
    with ZipFile(wheel) as source, ZipFile(damaged, "w") as target:
        for item in source.infolist():
            if not item.filename.endswith(
                "workspace/packages/bijux-pollenomics-lra/pyproject.toml"
            ):
                target.writestr(item, source.read(item))
    refused = run(damaged)
    assert refused.returncode != 0
    assert "missing packaged workspace metadata" in refused.stderr

    swapped = tmp_path / "swapped.whl"
    with ZipFile(wheel) as source, ZipFile(swapped, "w") as target:
        for item in source.infolist():
            data = source.read(item)
            if item.filename.endswith(
                "workspace/packages/bijux-pollenomics/pyproject.toml"
            ):
                data = data.replace(
                    b"[tool.bijux_pollenomics.architecture]",
                    b'[tool.bijux_pollenomics.architecture]\nrole = "engine"',
                )
            if item.filename.endswith(
                "workspace/packages/bijux-pollenomics-lra/pyproject.toml"
            ):
                data += b'\n[tool.bijux_pollenomics.architecture]\nrole = "host"\n'

            target.writestr(item, data)
    assert run(swapped).returncode != 0

    archive = next(tmp_path.glob("*.tar.gz"))
    extraction = tmp_path / "unpacked"
    extraction.mkdir()
    with tarfile.open(archive) as source_archive:
        source_archive.extractall(extraction, filter="data")
    unpacked = next(extraction.iterdir())
    archive_source = run(unpacked / "src")
    assert archive_source.returncode == 0, archive_source.stderr
    assert archive_source.stdout == accepted.stdout
    nested = tmp_path / "nested/packages/bijux-pollenomics"
    nested.parent.mkdir(parents=True)
    unpacked.rename(nested)
    nested_build = subprocess.run(
        [
            sys.executable,
            "-m",
            "build",
            "--wheel",
            "--no-isolation",
            "--outdir",
            str(tmp_path / "nested-wheel"),
            str(nested),
        ],
        cwd=tmp_path,
        env={**os.environ, "TMPDIR": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert nested_build.returncode == 0, nested_build.stdout + nested_build.stderr
    nested_source = run(nested / "src")
    assert nested_source.returncode == 0, nested_source.stderr
    assert nested_source.stdout == accepted.stdout


def test_source_only_contract_reads_workspace_without_installed_metadata(
    tmp_path: Path,
) -> None:
    repository = Path(__file__).resolve().parents[5]
    source = repository / "packages/bijux-pollenomics/src"
    script = (
        "import sys; from bijux_pollenomics.architecture import build_repository_architecture_contract; "
        "assert len(build_repository_architecture_contract().package_split) == 4; "
        "assert not any(name.startswith('bijux_pollenomics_lra') for name in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-S", "-c", script],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(source), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
