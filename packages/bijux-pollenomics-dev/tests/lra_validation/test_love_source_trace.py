"""Exercise the original LOVE trace on its authenticated example."""

from __future__ import annotations

import csv
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
TRACE = ROOT / "reports/science/analytical-love-ring-sensitivity/source-trace.R"
ARCHIVE = ROOT / "packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz"
CASE = (
    ROOT
    / "docs/report/method-certification/original-r-reference/reference-bundle/oracle/C0023.csv"
)


def test_source_trace_records_distinct_observed_failure_stages(tmp_path: Path) -> None:
    """A fresh trace preserves masking, numerical loss, and both wrapper gates."""
    rscript = shutil.which("Rscript")
    if rscript is None:
        pytest.skip("Rscript is required for the original source trace")
    output = tmp_path / "trace.csv"
    subprocess.run(
        [rscript, "--vanilla", str(TRACE), str(ARCHIVE), str(CASE), str(output)],
        check=True,
        timeout=60,
        capture_output=True,
        text=True,
    )
    with output.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    observed = {(row["scenario"], row["measure"]): row["value"] for row in rows}
    assert observed[("baseline", "reference_entries")] == "420"
    assert observed[("baseline", "masked_mean_cells")] == "70"
    assert observed[("baseline", "finite_mean_cells")] == "30"
    assert observed[("baseline", "negative_mean_cells")] == "16"
    assert observed[("zero_local_counts", "nonfinite_admitted_mean_cells")] == "30"
    assert observed[("loveoptim", "first_terrestrial_ring")] == "7"
    assert observed[("summaries", "lover_partial_mean")] == "0.2"
    assert observed[("summaries", "loveoptim_partial_mean")] == "NA"
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "love_source_status", TRACE.with_name("source_status.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    counts = module.summarize(Path(str(output) + ".cells.csv"))
    assert counts["baseline"] == {
        "basin_mask": 70,
        "finite_negative": 16,
        "finite_nonnegative": 14,
    }
    assert counts["zero_local_counts"] == {"basin_mask": 70, "nonfinite_unknown": 30}


def test_source_trace_refuses_changed_reference(tmp_path: Path) -> None:
    """A different reference must not receive the authenticated diagnosis."""
    rscript = shutil.which("Rscript")
    if rscript is None:
        pytest.skip("Rscript is required for the original source trace")
    altered = tmp_path / "altered.csv"
    altered.write_bytes(CASE.read_bytes() + b"\n")
    output = tmp_path / "trace.csv"
    completed = subprocess.run(
        [rscript, "--vanilla", str(TRACE), str(ARCHIVE), str(altered), str(output)],
        check=False,
        timeout=60,
        capture_output=True,
        text=True,
    )
    assert completed.returncode != 0
    assert not output.exists()


def test_independent_stage_classification_preserves_unknown_nonfinite() -> None:
    """Geometry precedes numeric status, without inventing a numerical cause."""
    import importlib.util

    path = TRACE.with_name("source_status.py")
    spec = importlib.util.spec_from_file_location("love_source_status", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.classify(6.45, 12.9, None) == "basin_mask"
    assert module.classify(7.5, 12.9, None) == "nonfinite_unknown"
    assert module.classify(7.5, 12.9, -0.2) == "finite_negative"
    assert module.classify(7.5, 12.9, 0.2) == "finite_nonnegative"


def test_reader_refuses_altered_trace(tmp_path: Path) -> None:
    """The recorded source diagnosis cannot be transferred to other cells."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "love_source_status", TRACE.with_name("source_status.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    trace = tmp_path / "cells.csv"
    trace.write_text(
        "scenario,ring,taxon,inner,basin_diameter,mean\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="trace identity"):
        module.read_retained_trace(trace)
