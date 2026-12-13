"""Verify conditional finite-order claims without inferring physical accuracy."""

from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    english_distance_order as subject,
)


def test_retained_receiver_order() -> None:
    root = Path(__file__).resolve().parents[5]
    report = Path(
        os.environ.get(
            "BIJUX_ENGLISH_RECEIVER_REPORT",
            root
            / "docs/report/pollen-reconstruction/author-lra-constrained/circular-receiver-domain/report.json",
        )
    )
    result = subject.inspect_report(report)
    assert result["coefficients"] == 1800
    assert result["comparisons"] == {"ahead": 6315, "tie": 210, "not_ordered": 0}
    contrast = Fraction(result["comersla_first_ring_abies_minus_castanea"])
    assert Fraction("0.57484210") < contrast < Fraction("0.57484211")
    assert "no kernel error bound" in result["scope"]


def test_recorded_distributions_require_complete_positive_rings() -> None:
    baseline = [Fraction(1)] * 4
    assert subject.compare_responses(baseline, [Fraction(2)] * 4) == "tie"
    assert subject.compare_responses([Fraction(4), *baseline[:3]], baseline) == "ahead"
    assert (
        subject.compare_responses(baseline, [Fraction(4), *baseline[:3]])
        == "not_ordered"
    )
    for invalid in ([Fraction(1)] * 3, [Fraction(0)] * 4, [True] * 4):
        with pytest.raises(ValueError):
            subject.compare_responses(invalid, baseline)


def test_changed_source_is_refused(tmp_path: Path) -> None:
    report = tmp_path / "report.json"
    report.write_text("{}")
    with pytest.raises(ValueError, match="identity"):
        subject.inspect_report(report)


def test_rehashed_gap_in_retained_geometry_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[5]
    original = Path(
        os.environ.get(
            "BIJUX_ENGLISH_RECEIVER_REPORT",
            root
            / "docs/report/pollen-reconstruction/author-lra-constrained/circular-receiver-domain/report.json",
        )
    )
    report = json.loads(original.read_bytes())
    report["response_tables"]["author:BECKHAM"]["ring_bounds_m"][1][0] = 501
    raw = json.dumps(report).encode()
    changed = tmp_path / "changed.json"
    changed.write_bytes(raw)
    monkeypatch.setattr(subject, "REPORT_SHA256", hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError, match="geometry"):
        subject.inspect_report(changed)
