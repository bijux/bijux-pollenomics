"""Finite root evidence and real Hellinger consumer panel reweighting."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    hellinger_panel,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.hellinger_panel import (
    RootTerm,
)


@pytest.fixture
def checker() -> Path:
    """Select the explicitly supplied Lean checker, if available."""
    value = os.environ.get("BIJUX_LRA_HELLINGER_PANEL_CHECKER")
    if not value:
        pytest.skip("Lean panel checker was not selected")
    return Path(value)


def terms() -> list[RootTerm]:
    """Supply synthetic donors with exact square panel masses 1/4 and 1."""
    return [
        {"weight": 1, "panelRoot": 5, "oldA": 3, "oldB": 4, "newA": 6, "newB": 8},
        {"weight": 1, "panelRoot": 10, "oldA": 8, "oldB": 6, "newA": 8, "newB": 6},
    ]


def raw(checker: Path, request: Any) -> subprocess.CompletedProcess[str]:
    """Submit a direct protocol request to the real checker."""
    return subprocess.run(
        [str(checker)],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )


def test_checked_panel_reweighting_on_actual_barycentre(checker: Path) -> None:
    """The adjusted panel matches restriction after the actual full prediction."""
    assert os.environ["BIJUX_LRA_HELLINGER_PANEL_CHECKER"] == str(checker)
    result = hellinger_panel.checked_panel(10, terms(), checker)
    assert result["exact_first_share"] == str(Fraction(121, 221))
    after = result["post_restriction"]
    adjusted = result["reweighted_restriction"]
    unadjusted = result["unadjusted_restriction"]
    assert (
        isinstance(after, dict)
        and isinstance(adjusted, dict)
        and isinstance(unadjusted, dict)
    )
    assert after["a"] == pytest.approx(float(Fraction(121, 221)), abs=1e-15, rel=0)
    assert after["a"] == pytest.approx(adjusted["a"], abs=1e-15, rel=0)
    assert after["b"] == pytest.approx(adjusted["b"], abs=1e-15, rel=0)
    assert abs(after["a"] - unadjusted["a"]) > 0.04


def test_zero_weights_and_undefined_panel_mass(checker: Path) -> None:
    """A positive-panel zero-weight donor is allowed; zero panel roots refuse."""
    rows = terms()
    rows[0]["weight"] = 0
    result = hellinger_panel.checked_panel(10, rows, checker)
    assert result["post_restriction"]["a"] == pytest.approx(0.64)
    rows[0]["panelRoot"] = 0
    rows[0]["oldA"] = rows[0]["oldB"] = 0
    with pytest.raises(ValueError, match="checker refused"):
        hellinger_panel.checked_panel(10, rows, checker)
    rows = terms()
    for row in rows:
        row["weight"] = 0
    with pytest.raises(ValueError, match="checker refused"):
        hellinger_panel.checked_panel(10, rows, checker)
    rows = terms()
    for row in rows:
        row["panelRoot"] = row["oldA"] = row["oldB"] = 0
    with pytest.raises(ValueError, match="checker refused"):
        hellinger_panel.checked_panel(10, rows, checker)


def test_checker_rejects_malformed_and_changed_claims(checker: Path) -> None:
    """Invalid ratios, roots, rosters and numeric encodings do not certify."""
    request: dict[str, Any] = {
        "scale": 10,
        "terms": terms(),
        "numerator": 121,
        "denominator": 221,
    }
    assert raw(checker, request).stdout.strip() == "accepted"
    for field, value in (
        ("numerator", 122),
        ("denominator", 220),
        ("scale", 0),
        ("terms", []),
        ("scale", True),
    ):
        candidate = deepcopy(request)
        candidate[field] = value
        assert raw(checker, candidate).returncode != 0
    candidate = deepcopy(request)
    candidate["terms"][0]["newA"] += 1
    assert raw(checker, candidate).returncode != 0
    assert raw(checker, None).returncode != 0


def test_checked_snapshot_survives_caller_mutation(
    checker: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The consumer uses the same owned integer fields that were checked."""
    rows = terms()
    run = subprocess.run

    def mutate_then_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        rows[0]["oldA"] = 99
        return run(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", mutate_then_run)
    result = hellinger_panel.checked_panel(10, rows, checker)
    assert result["exact_first_share"] == str(Fraction(121, 221))
    assert result["post_restriction"]["a"] == pytest.approx(float(Fraction(121, 221)))
