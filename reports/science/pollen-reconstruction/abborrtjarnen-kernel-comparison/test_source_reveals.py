"""Exercise the bounded original-source ABB comparison when R is available."""

import json
from pathlib import Path
import shutil
import subprocess

import pytest


def test_original_source_reveals_and_refusals(tmp_path: Path) -> None:
    rscript = shutil.which("Rscript")
    if rscript is None:
        pytest.skip("Rscript is unavailable")
    available = subprocess.run(
        [
            rscript,
            "--vanilla",
            "-e",
            'quit(status=if (requireNamespace("jsonlite", quietly=TRUE)) 0 else 1)',
        ],
        check=False,
        capture_output=True,
    )
    if available.returncode:
        pytest.skip("R jsonlite is unavailable")
    root = Path(__file__).resolve().parents[4]
    script = Path(__file__).with_name("source_reveals.R")
    output = tmp_path / "source-r"
    argv = [rscript, "--vanilla", str(script), str(root), str(output)]
    subprocess.run(argv, check=True, capture_output=True, text=True)
    result = json.loads((output / "result.json").read_text())
    assert result["taxa"] == ["Betula", "Pinus sylvestris"]
    assert result["counts"] == [578, 1131]
    assert result["source_r_cover_percent"] == [33.249, 66.751]
    assert result["max_factor_gap"] <= 1e-12
    assert result["wrong_unit_refused"] is True
    assert result["wrong_axis_refused"] is True
    repeat = subprocess.run(argv, check=False, capture_output=True, text=True)
    assert repeat.returncode != 0
    false_root = tmp_path / "different-repository"
    archive = (
        false_root / "packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz"
    )
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"not the pinned source archive")
    refused = tmp_path / "refused"
    changed = subprocess.run(
        [rscript, "--vanilla", str(script), str(false_root), str(refused)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert changed.returncode != 0
    assert "source identity differs" in changed.stderr
    assert not refused.exists()
