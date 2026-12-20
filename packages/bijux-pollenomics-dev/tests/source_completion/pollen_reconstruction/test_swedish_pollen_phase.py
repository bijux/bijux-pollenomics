"""Check common origin shifts, endpoint assignment and native-source custody."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    swedish_pollen_phase as subject,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_denominator_support import (
    source as source_owner,
)

ROOT = next(
    path for path in Path(__file__).resolve().parents if (path / "configs").is_dir()
)


def _checker() -> Path:
    selected = os.environ.get("BIJUX_LRA_SWEDISH_POLLEN_PHASE_CHECKER")
    if selected is None:
        pytest.skip("BIJUX_LRA_SWEDISH_POLLEN_PHASE_CHECKER is not configured")
    return Path(selected)


def _code_at(result: dict[str, Any], index: int, phase_tenths: int) -> str:
    matches = [
        cell for cell in result["cells"] if cell["lo"] < phase_tenths <= cell["hi"]
    ]
    assert len(matches) == 1
    return str(matches[0]["statuses"][index])


def _blocks(result: dict[str, Any], index: int, code: str) -> list[tuple[int, int]]:
    groups: list[tuple[int, int, str]] = []
    for cell in result["cells"]:
        value = cell["statuses"][index]
        if groups and groups[-1][2] == value:
            groups[-1] = (groups[-1][0], cell["hi"], value)
        else:
            groups.append((cell["lo"], cell["hi"], value))
    return [(lo, hi) for lo, hi, value in groups if value == code]


def test_native_source_common_phase_partition_with_compiled_checker() -> None:
    """Reconcile the actual roster, all phase cells and maintained decisions."""
    selected = os.environ.get("BIJUX_LRA_SWEDISH_POLLEN_PHASE_CHECKER")
    if selected is None:
        pytest.skip("BIJUX_LRA_SWEDISH_POLLEN_PHASE_CHECKER is not configured")
    result = subject.inspect_source(ROOT, Path(selected))
    assert result["checker_sha256"] == sha256(Path(selected).read_bytes()).hexdigest()
    assert len(result["samples"]) == 121
    assert len(result["cells"]) == 121
    assert len(result["comparisons"]) == len(result["baseline_statuses"]) == 48
    assert result["phase_domain"] == "(-250,250]"
    cells = result["cells"]
    assert cells[0]["lo"] == -2500 and cells[-1]["hi"] == 2500
    assert all(
        left["hi"] == right["lo"] for left, right in zip(cells, cells[1:], strict=False)
    )
    for cell in cells:
        assert cell["lo"] < cell["hi"]
        for sample, bin_index in zip(result["samples"], cell["bins"], strict=True):
            assert 5000 * bin_index + cell["hi"] <= sample["age"]
            assert sample["age"] <= 5000 * (bin_index + 1) + cell["lo"]
    comparisons = result["comparisons"]
    low = comparisons.index((10, 9, "Alnus", "0.005"))
    high = comparisons.index((10, 9, "Alnus", "0.01"))
    assert _blocks(result, low, "+-") == [(-922, 124)]
    assert _blocks(result, high, "+-") == [(-922, 88)]
    assert _code_at(result, high, 0) == _code_at(result, high, 88) == "+-"
    assert _code_at(result, high, 90) != "+-"
    other = comparisons.index((1, 0, "Alnus", "0.005"))
    assert _code_at(result, other, 0) == "--"
    assert _code_at(result, other, 110) == "-+"


def test_on_demand_source_cli() -> None:
    checker = _checker().resolve()
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_pollen_phase",
            str(ROOT),
            "--checker",
            str(checker),
        ],
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert result.returncode == 0
    account = json.loads(result.stdout)
    assert account["phase_domain"] == "(-250,250]"
    assert len(account["samples"]) == len(account["cells"]) == 121


def _request(kind: str) -> dict[str, Any]:
    base = 0 if kind == "zero_support" else 100
    samples = [
        {
            "owner": 1,
            "site": 0,
            "age": 2500,
            "native": base,
            "panel": base,
            "alnus": 50 if base else 0,
            "plantago": 0,
        },
        {
            "owner": 2,
            "site": 0,
            "age": -2500,
            "native": base,
            "panel": base,
            "alnus": 51 if kind == "opposition" else 50 if base else 0,
            "plantago": 0,
        },
        {
            "owner": 3,
            "site": 1,
            "age": 2500,
            "native": base,
            "panel": base,
            "alnus": 50 if base else 0,
            "plantago": 0,
        },
        {
            "owner": 4,
            "site": 1,
            "age": -2500,
            "native": base,
            "panel": base,
            "alnus": 49 if kind == "opposition" else 50 if base else 0,
            "plantago": 0,
        },
    ]
    bins = [0, -1, 0, -1]
    statuses = subject._statuses(samples, bins)
    return {
        "samples": samples,
        "cells": [{"lo": -2500, "hi": 2500, "bins": bins, "statuses": statuses}],
    }


def _run(checker: Path, request: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(checker)],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        check=False,
        timeout=45,
    )


def test_checker_distinguishes_missing_zero_weak_and_exact_threshold() -> None:
    checker = _checker()
    for kind, code in (
        ("zero_support", "zero_support"),
        ("weak", "weak"),
        ("opposition", "+-"),
    ):
        request = _request(kind)
        assert request["cells"][0]["statuses"][24] == code
        result = _run(checker, request)
        assert (result.returncode, result.stdout.strip()) == (
            0,
            "swedish-phase-partition-accepted",
        )
    missing = _request("weak")
    missing["samples"] = missing["samples"][:-1]
    missing["cells"][0]["bins"] = missing["cells"][0]["bins"][:-1]
    missing["cells"][0]["statuses"] = subject._statuses(
        missing["samples"], missing["cells"][0]["bins"]
    )
    assert missing["cells"][0]["statuses"][24] == "missing"
    assert _run(checker, missing).returncode == 0


def test_reversed_bins_and_threshold_boundaries() -> None:
    checker = _checker()
    request = _request("opposition")
    for sample, bin_index in zip(request["samples"], (0, -1, 0, -1), strict=True):
        sample["native"] = sample["panel"] = 200
        sample["alnus"] = 100 if bin_index == 0 else 101 if sample["site"] == 0 else 99
    cell = request["cells"][0]
    cell["statuses"] = subject._statuses(request["samples"], cell["bins"])
    assert cell["statuses"][0] == "+-" and cell["statuses"][24] == "weak"
    assert _run(checker, request).returncode == 0
    for sample in request["samples"]:
        sample["age"] = -sample["age"]
    cell["bins"] = [-value - 1 for value in cell["bins"]]
    cell["statuses"] = subject._statuses(request["samples"], cell["bins"])
    assert cell["statuses"][0] == "-+" and cell["statuses"][24] == "weak"
    assert _run(checker, request).returncode == 0


def test_checker_refuses_gaps_overlaps_changed_samples_and_independent_shifts() -> None:
    checker = _checker()
    sample = {
        "owner": 1,
        "site": 0,
        "age": 0,
        "native": 2,
        "panel": 2,
        "alnus": 1,
        "plantago": 0,
    }
    first = {"lo": -2500, "hi": 0, "bins": [0], "statuses": ["missing"] * 48}
    second = {"lo": 0, "hi": 2500, "bins": [-1], "statuses": ["missing"] * 48}
    valid: dict[str, Any] = {"samples": [sample], "cells": [first, second]}
    assert _run(checker, valid).returncode == 0
    changes = []
    for value in (1, -1):
        changed = deepcopy(valid)
        changed["cells"][1]["lo"] = value
        changes.append(changed)
    changed = deepcopy(valid)
    changed["cells"][0]["bins"] = [-1]
    changes.append(changed)
    changed = deepcopy(valid)
    changed["cells"][0]["statuses"][0] = "weak"
    changes.append(changed)
    changed = deepcopy(valid)
    changed["samples"][0]["age"] = -1
    changes.append(changed)
    changed = deepcopy(valid)
    changed["samples"][0]["site"] = 2
    changes.append(changed)
    changed = deepcopy(valid)
    changed["cells"][0]["bins"] = []
    changes.append(changed)
    changed = deepcopy(valid)
    changed["samples"].append(deepcopy(sample))
    changes.append(changed)
    changed = deepcopy(valid)
    changed["lake_phases"] = [0, 1]
    changes.append(changed)
    changed = deepcopy(valid)
    changed["cells"][0]["lake_phases"] = [0, 1]
    changes.append(changed)
    assert all(_run(checker, changed).returncode != 0 for changed in changes)


def test_source_changed_identity_and_checker_path_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checker = _checker()
    read_bytes = Path.read_bytes

    def altered(path: Path) -> bytes:
        data = read_bytes(path)
        return data + b" " if path == ROOT / subject.RAW else data

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_bytes", altered)
        with pytest.raises(ValueError, match="source identity"):
            subject.inspect_source(ROOT, checker)
    shadow_dir = tmp_path / "shadow"
    shadow_dir.mkdir()
    marker = tmp_path / "shadow-ran"
    fake = shadow_dir / "phase-path-only"
    fake.write_text(
        f"#!/bin/sh\ntouch '{marker}'\necho swedish-phase-partition-accepted\n"
    )
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(shadow_dir))
    with pytest.raises(FileNotFoundError):
        subject.inspect_source(ROOT, Path("phase-path-only"))
    assert not marker.exists()
    copied = tmp_path / "actual-checker"
    shutil.copy2(checker, copied)
    real_run = subprocess.run

    def change_after_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        result = real_run(*args, **kwargs)
        copied.write_bytes(copied.read_bytes() + b"changed")
        return result

    monkeypatch.setattr(subprocess, "run", change_after_run)
    with pytest.raises(ValueError, match="checker changed"):
        subject.inspect_source(ROOT, copied)


@pytest.mark.parametrize("changed", ["dataset", "chronology", "bin"])
def test_source_owner_and_bin_aliases_refuse(
    monkeypatch: pytest.MonkeyPatch, changed: str
) -> None:
    checker = _checker()
    snapshot = source_owner._snapshot

    def altered(root: Path) -> tuple[dict[str, bytes], dict[str, Any]]:
        raw, decoded = snapshot(root)
        row = next(
            entry
            for entry in decoded[subject.RAW]["rows"]
            if entry["site"].get("dataset", {}).get("datasetid") == 53995
        )
        if changed == "dataset":
            row["site"]["dataset"]["datasetid"] = 53995.0
        elif changed == "chronology":
            row["site"]["collectionunit"]["dataset"]["samples"][0]["ages"][0][
                "chronologyid"
            ] = 38418.0
        else:
            decoded[subject.REPORT]["windows"][0]["bin_index"] = float(
                decoded[subject.REPORT]["windows"][0]["bin_index"]
            )
        return raw, decoded

    monkeypatch.setattr(source_owner, "_snapshot", altered)
    with pytest.raises(ValueError):
        subject.inspect_source(ROOT, checker)
