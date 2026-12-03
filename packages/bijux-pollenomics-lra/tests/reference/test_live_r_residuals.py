"""Synthetic oracle outputs distinguish missing finite comparisons from zero error."""

import json
from pathlib import Path
import shutil
import subprocess
from subprocess import CompletedProcess

import numpy as np
import pytest

from .lra_oracle import run_live_r
from .lra_oracle.cases import Case


def test_numeric_report_retains_finite_pair_denominators_and_mask_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cases = [
        Case("missing", "tf", "synthetic", "1", np.array([np.nan])),
        Case("exact", "tf", "synthetic", "1", np.array([1.0])),
        Case("mixed", "tf", "synthetic", "1", np.array([1.0, np.nan])),
        Case("bad-mask", "tf", "synthetic", "1", np.array([np.nan])),
        Case("infinity", "tf", "synthetic", "1", np.array([np.inf, -np.inf])),
        Case("bad-infinity", "tf", "synthetic", "1", np.array([np.inf])),
        Case("offset", "tf", "synthetic", "1", np.array([1.0]), rtol=0, atol=0.2),
        Case("overflow", "tf", "synthetic", "1", np.array([1e308]), rtol=2, atol=0),
        Case(
            "finite-extreme", "tf", "synthetic", "1", np.array([1e308]), rtol=0, atol=0
        ),
    ]
    monkeypatch.setattr(run_live_r, "build_cases", lambda _output: ([], cases))
    monkeypatch.setattr(shutil, "which", lambda _name: "/synthetic/Rscript")
    output = tmp_path / "oracle"

    def fake_execution(*_args: object, **_kwargs: object) -> CompletedProcess[str]:
        (output / "R_case_status.csv").write_text(
            "id,status,message\n"
            + "".join(f"C{i:04},completed,\n" for i in range(len(cases)))
        )
        for index, values in enumerate(
            ("NaN", "1", "1\nNaN", "1", "Inf\n-Inf", "-Inf", "1.125", "-1e308", "1e308")
        ):
            (output / f"C{index:04}.csv").write_text("value\n" + values + "\n")
        return CompletedProcess([], 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_execution)
    assert run_live_r.main(["--output", str(output)]) == 1

    report = json.loads((output / "report.json").read_text())
    by_name = {row["name"]: row for row in report["cases"]}
    assert by_name["missing"]["status"] == "passed"
    assert by_name["missing"]["finite_pairs"] == 0
    assert by_name["missing"]["max_abs_error"] is None
    assert by_name["exact"]["finite_pairs"] == 1
    assert by_name["exact"]["max_abs_error"] == 0.0
    assert by_name["mixed"]["finite_pairs"] == 1
    assert by_name["mixed"]["max_abs_error"] == 0.0
    assert by_name["bad-mask"]["status"] == "failed"
    assert "finite_pairs" not in by_name["bad-mask"]
    assert "max_abs_error" not in by_name["bad-mask"]
    assert by_name["infinity"]["status"] == "passed"
    assert by_name["infinity"]["finite_pairs"] == 0
    assert by_name["infinity"]["max_abs_error"] is None
    assert by_name["bad-infinity"]["status"] == "failed"
    assert "finite_pairs" not in by_name["bad-infinity"]
    assert by_name["offset"]["finite_pairs"] == 1
    assert by_name["offset"]["max_abs_error"] == 0.125
    assert by_name["overflow"]["status"] == "failed"
    assert "absolute error exceeds binary64" in by_name["overflow"]["reason"]
    assert "max_abs_error" not in by_name["overflow"]
    assert by_name["finite-extreme"]["status"] == "passed"
    assert by_name["finite-extreme"]["finite_pairs"] == 1
    assert by_name["finite-extreme"]["max_abs_error"] == 0.0
    json.loads(
        (output / "report.json").read_text(),
        parse_constant=lambda token: (_ for _ in ()).throw(ValueError(token)),
    )
