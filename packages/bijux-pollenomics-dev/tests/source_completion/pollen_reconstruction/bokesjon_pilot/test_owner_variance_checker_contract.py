"""Variance checking must bind the emitted result to a distinct checker response."""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_weighting,
)


def test_checker_receives_emitted_population_variance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[dict[str, Any]] = []

    def fake_run(args: list[str], **kwargs: Any) -> SimpleNamespace:
        if args == ["weighted"]:
            return SimpleNamespace(returncode=0, stdout=b"weighted-accepted\n")
        payload = json.loads(kwargs["input"])
        captured.append(payload)
        assert payload["variance_den"] > 0
        return SimpleNamespace(returncode=0, stdout=b"resampling-variance-accepted\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    result = sample_weighting._owner_resampling(
        [[9, 1], [2, 9], [1, 1]],
        [1.0, 1.0],
        [1.0, 1.0],
        [1, 2, 3],
        weighted_checker=Path("weighted"),
        resampling_checker=Path("resampling"),
    )
    assert len(captured) == 1
    assert Fraction(
        captured[0]["variance_num"], captured[0]["variance_den"]
    ) == Fraction(result["population_variance_betula_percent_squared"])


def test_legacy_checker_response_does_not_claim_variance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_run(args: list[str], **_kwargs: Any) -> SimpleNamespace:
        return SimpleNamespace(
            returncode=0,
            stdout=b"weighted-accepted\n"
            if args == ["weighted"]
            else b"resampling-accepted\n",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(ValueError, match="checker refused"):
        sample_weighting._owner_resampling(
            [[9, 1], [2, 9], [1, 1]],
            [1.0, 1.0],
            [1.0, 1.0],
            [1, 2, 3],
            weighted_checker=Path("weighted"),
            resampling_checker=Path("old-checker"),
        )
