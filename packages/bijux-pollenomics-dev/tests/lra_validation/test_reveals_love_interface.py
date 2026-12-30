"""Replay the retained paired author calculation through the supported API."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.timeout(120)
def test_retained_paired_author_interface_preserves_signed_results(
    tmp_path: Path,
) -> None:
    source = os.environ.get("BIJUX_LANDCLIM_AUTHOR_REFERENCE")
    if not source:
        pytest.skip("Pinned author-reference capsule was not selected")
    repository = Path(__file__).resolve().parents[4]
    account = repository / "reports/science/reveals-love-interface"
    output = tmp_path / "paired-author-interface"
    result = subprocess.run(
        [
            sys.executable,
            str(account / "replay.py"),
            "--repository",
            str(repository),
            "--source-root",
            source,
            "--output",
            str(output),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert result.returncode == 0, result.stderr
    historical = json.loads((account / "report.json").read_bytes())
    current = json.loads((output / "report.json").read_bytes())
    for field in (
        "source_inputs_sha256",
        "regional_draws_sha256",
        "love_manifest_regional_draw_hash",
        "love_sample_shape",
        "finite_local_draw_cells",
        "negative_local_draw_cells",
    ):
        assert current[field] == historical[field], field
    assert current["shape_refusal"] is True
    assert current["minimum_local_cover"] == pytest.approx(
        historical["minimum_local_cover"], rel=0, abs=1e-12
    )
