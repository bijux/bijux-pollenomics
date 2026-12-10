"""Check the actual Bokesjon sensitivity with same-job compiled checkers."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_contributions,
    sample_weighting,
)


def test_source_owner_resampling_account(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    names = (
        "BIJUX_BOKESJON_REPOSITORY",
        "BIJUX_LRA_NORMALIZATION_CHECKER",
        "BIJUX_LRA_WEIGHTED_CHECKER",
        "BIJUX_LRA_RESAMPLING_CHECKER",
    )
    selected = [os.environ.get(name) for name in names]
    if any(value is None for value in selected):
        if os.environ.get("BIJUX_LRA_REQUIRE_RESAMPLING") == "1":
            pytest.fail("Bokesjon source and same-job checkers are required")
        pytest.skip("Bokesjon source and compiled checkers were not selected")
    root, normalization, weighted, checker = [
        Path(value) for value in selected if value is not None
    ]
    pinned = sample_contributions._pinned_bytes

    def boke_only(path: Path, size: int, digest: str) -> bytes:
        assert path.name != sample_contributions.SOURCES["KRAG"][0]
        return pinned(path, size, digest)

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", boke_only)
    original = subprocess.run
    captured: list[dict[str, Any]] = []

    def run(*args: Any, **kwargs: Any) -> Any:
        if args and args[0] == [str(checker)]:
            captured.append(json.loads(kwargs["input"]))
        return original(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)
    result = sample_weighting.run(
        root,
        tmp_path / "result",
        owner_resampling=True,
        normalization_checker=normalization,
        weighted_normalization_checker=weighted,
        resampling_checker=checker,
    )
    law = result["owner_resampling"]
    assert law["ordered_draws"] == 27 and len(law["outcomes"]) == 10
    assert float(Fraction(law["expected_betula_percent"])) == pytest.approx(
        52.2485360721
    )
    assert len(captured) == 1
    witness = captured[0]
    assert Fraction(witness["variance_num"], witness["variance_den"]) == Fraction(
        law["population_variance_betula_percent_squared"]
    )
    assert [owner["id"] for owner in witness["owners"]] == [552419, 552422, 552421]

    def rejected(payload: dict[str, Any]) -> None:
        response = original(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert response.returncode == 1 and response.stdout == b"rejected\n"

    for field in (
        "multiplicity",
        "probability_num",
        "count_first",
        "weight_first",
        "percent_num",
        "percent_den",
        "common_factor",
    ):
        changed = deepcopy(witness)
        changed["rows"][1][field] += 1
        rejected(changed)
    for field in (
        "common",
        "expected_num",
        "expected_den",
        "variance_num",
        "variance_den",
    ):
        changed = deepcopy(witness)
        changed[field] += 1
        rejected(changed)
    changed = deepcopy(witness)
    changed["rows"][1]["owners"][0] = changed["owners"][2]["id"]
    rejected(changed)
    changed = deepcopy(witness)
    changed["owners"][1]["id"] = changed["owners"][0]["id"]
    rejected(changed)
    changed = deepcopy(witness)
    changed["rows"].pop()
    rejected(changed)
    changed = deepcopy(witness)
    changed["variance_den"] = 0
    rejected(changed)
    for invalid in (-1, True, "1"):
        changed = deepcopy(witness)
        changed["variance_num"] = invalid
        rejected(changed)
    legacy = deepcopy(witness)
    legacy.pop("variance_num")
    legacy.pop("variance_den")
    response = original(
        [str(checker)],
        input=json.dumps(legacy).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert (response.returncode, response.stdout) == (0, b"resampling-accepted\n")
    for field in ("variance_num", "variance_den"):
        incomplete = deepcopy(witness)
        incomplete.pop(field)
        response = original(
            [str(checker)],
            input=json.dumps(incomplete).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (response.returncode, response.stdout) == (1, b"rejected\n")
