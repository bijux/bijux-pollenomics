"""Build real wheels and exercise the installed producer outside the checkout."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

ROOT = Path(__file__).absolute().parents[6]
MODULE = "bijux_pollenomics_dev.source_completion.love.analytical_report"


@pytest.mark.integration
@pytest.mark.timeout(240)
def test_real_wheels_have_no_checkout_fallback(tmp_path: Path) -> None:
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment.update(
        PYTHONDONTWRITEBYTECODE="1", UV_CACHE_DIR=str(tmp_path / "uv-cache")
    )

    def command(
        argv: list[str], *, cwd: Path = ROOT, success: bool = True
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            argv,
            cwd=cwd,
            env=environment,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if success:
            assert result.returncode == 0, result.stdout + result.stderr
        return result

    wheels = tmp_path / "wheels"
    for package in (
        "bijux-pollenomics",
        "bijux-pollenomics-lra",
        "bijux-pollenomics-dev",
    ):
        command(
            [
                "uv",
                "build",
                "--package",
                package,
                "--wheel",
                "--out-dir",
                str(wheels),
                "--python",
                sys.executable,
            ]
        )
    requirements = tmp_path / "requirements.txt"
    command(
        [
            "uv",
            "export",
            "--frozen",
            "--package",
            "bijux-pollenomics-dev",
            "--no-default-groups",
            "--no-emit-workspace",
            "--output-file",
            str(requirements),
        ]
    )
    installed = tmp_path / "installed"
    command(["uv", "venv", str(installed), "--python", sys.executable])
    python = installed / "bin/python"
    command(
        [
            "uv",
            "pip",
            "install",
            "--python",
            str(python),
            "--require-hashes",
            "-r",
            str(requirements),
        ]
    )
    built = sorted(wheels.glob("*.whl"))
    assert len(built) == 3
    command(
        [
            "uv",
            "pip",
            "install",
            "--python",
            str(python),
            "--no-deps",
            *(str(path) for path in built),
        ]
    )
    outside = Path(ROOT.anchor)
    output = tmp_path / "outside-report"
    result = command(
        [str(python), "-I", "-B", "-m", MODULE, "--output", str(output)], cwd=outside
    )
    pin = result.stdout.strip()
    assert hashlib.sha256((output / "manifest.json").read_bytes()).hexdigest() == pin
    report = json.loads((output / "report.json").read_bytes())
    assert report["execution"]["mode"] == "installed"
    assert (report["negative_cells"], report["above_one_cells"]) == (16, 6)
    inspect = command(
        [
            str(python),
            "-I",
            "-B",
            "-c",
            f"""
import json
from pathlib import Path
import bijux_pollenomics, bijux_pollenomics_dev, bijux_pollenomics_lra
from {MODULE}.reading import read_report
modules = (bijux_pollenomics, bijux_pollenomics_dev, bijux_pollenomics_lra)
assert all(Path(m.__file__).is_relative_to(Path({str(installed)!r})) for m in modules)
read_report(Path({str(output)!r}), expected_manifest_sha256={pin!r})
print(json.dumps([m.__file__ for m in modules]))
""",
        ],
        cwd=outside,
    )
    origins: list[str] = json.loads(inspect.stdout)
    engine = Path(origins[2]).parent
    resource = engine / "resources/data/LOVEexamplePollen.json"
    raw = resource.read_bytes()
    resource.unlink()
    try:
        missing = command(
            [
                str(python),
                "-I",
                "-B",
                "-m",
                MODULE,
                "--output",
                str(tmp_path / "missing-resource"),
            ],
            cwd=outside,
            success=False,
        )
        assert missing.returncode != 0 and "LOVEexamplePollen.json" in missing.stderr
        assert not (tmp_path / "missing-resource").exists()
    finally:
        resource.write_bytes(raw)
    crossed = command(
        [
            str(python),
            "-I",
            "-B",
            "-m",
            MODULE,
            "--repository",
            str(ROOT),
            "--output",
            str(tmp_path / "crossed"),
        ],
        cwd=outside,
        success=False,
    )
    assert (
        crossed.returncode != 0 and "differs from executed LRA origin" in crossed.stderr
    )
    assert not (tmp_path / "crossed").exists()
    command(
        ["uv", "pip", "uninstall", "--python", str(python), "bijux-pollenomics-dev"]
    )
    absent = command(
        [
            str(python),
            "-I",
            "-B",
            "-m",
            MODULE,
            "--output",
            str(tmp_path / "missing-producer"),
        ],
        cwd=outside,
        success=False,
    )
    assert absent.returncode != 0 and "bijux_pollenomics_dev" in absent.stderr
    assert not (tmp_path / "missing-producer").exists()
    receipt: dict[str, Any] = {
        "isolated": True,
        "cwd": str(outside),
        "wheel_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in built
        },
        "origins": origins,
        "manifest_sha256": pin,
        "current_report": report,
        "missing_resource_refused": True,
        "missing_developer_package_refused": True,
        "crossed_root_refused": True,
    }
    (tmp_path / "installed-receipt.json").write_text(
        json.dumps(receipt, sort_keys=True, indent=2) + "\n"
    )
