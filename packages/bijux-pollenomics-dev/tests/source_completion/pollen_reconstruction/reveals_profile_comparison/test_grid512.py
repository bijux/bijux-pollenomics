"""Pinned public source qualification and explicit missing-source behavior."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.reveals_profile_comparison import (
    grid512,
)

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "configs").is_dir())


def test_altered_source_refuses_before_reference_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Wrong source bytes cannot be admitted as the pinned public example."""
    source = tmp_path / "inputs"
    source.mkdir()
    manifest = json.loads(
        (Path(grid512.__file__).parent / "grid512_sources.json").read_bytes()
    )
    (source / next(iter(manifest))).write_bytes(b"not-the-pinned-source")
    original = subprocess.run

    def observe(command: list[str], *args: Any, **kwargs: Any) -> Any:
        if command[0] == "Rscript":
            raise AssertionError("reference was executed")
        return original(command, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", observe)
    with pytest.raises(ValueError, match="source identity differs"):
        grid512.replay(ROOT, source, tmp_path / "output")


def test_source_qualified_grid512_reference(tmp_path: Path) -> None:
    """Compare all 31 means/SEs against the pinned original R example."""
    selected = os.environ.get("BIJUX_REVEALS_GRID512_SOURCE")
    if not selected:
        pytest.skip("pinned grid-512 source files were not selected")
    if shutil.which("Rscript") is None:
        pytest.fail("selected grid-512 replay requires Rscript")
    result = grid512.replay(ROOT, Path(selected), tmp_path / "result")
    assert result["taxa"] == 31
    assert result["site_support"] == 6
    assert result["individual_sites_checked"] == 6
    assert result["delta_site_taxon_rows"] == 186
    table_path = tmp_path / "result" / "site-profile-comparison.csv"
    import hashlib

    import numpy as np
    import pandas as pd

    assert (
        hashlib.sha256(table_path.read_bytes()).hexdigest()
        == result["site_comparison_sha256"]
    )
    rows = pd.read_csv(table_path)
    assert (
        len(rows) == 186
        and rows["site"].nunique() == 6
        and rows["taxon"].nunique() == 31
    )
    np.testing.assert_allclose(
        rows["source_mean"], rows["delta_mean"], atol=1e-11, rtol=1e-10
    )
    assert not np.allclose(rows["source_se"], rows["delta_se"], atol=1e-11, rtol=1e-10)
    assert result["bootstrap_draws"] == 1000
    assert len(result["source_sha256"]) == 16


def test_existing_output_is_preserved(tmp_path: Path) -> None:
    """A previous artifact is never replaced by a new source replay."""
    output = tmp_path / "existing"
    output.mkdir()
    marker = output / "marker"
    marker.write_text("preserve")
    with pytest.raises(FileExistsError):
        grid512.replay(ROOT, tmp_path / "missing-source", output)
    assert marker.read_text() == "preserve"


def test_cli_reports_missing_source_without_comparison_receipt(tmp_path: Path) -> None:
    """An absent external source cannot become a successful reference claim."""
    import sys

    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        str(ROOT / f"packages/{name}/src")
        for name in (
            "bijux-pollenomics",
            "bijux-pollenomics-dev",
            "bijux-pollenomics-lra",
        )
    )
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    output = tmp_path / "missing-source-result"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.source_completion.pollen_reconstruction.reveals_profile_comparison",
            "--repository",
            str(ROOT),
            "--source",
            str(tmp_path / "absent"),
            "--output",
            str(output),
        ],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 2
    assert json.loads(result.stdout)["status"] == "refused"
    assert not (output / "comparison.json").exists()
