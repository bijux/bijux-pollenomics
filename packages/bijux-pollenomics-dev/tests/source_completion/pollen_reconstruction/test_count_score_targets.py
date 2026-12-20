"""Bound the retained scoring interpretations without refitting predictors."""

from __future__ import annotations

import csv
from fractions import Fraction
import io
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    count_score_targets as scores,
)

ROOT = Path(__file__).resolve().parents[5]


def test_exact_count_law_and_effort() -> None:
    p = Fraction(1, 5)
    assert scores.expected_binary_count_mae(1, p, Fraction(0)) == Fraction(1, 5)
    assert scores.expected_binary_count_mae(1, p, p) == Fraction(8, 25)
    assert scores.expected_binary_count_mae(2, p, p) == Fraction(32, 125)
    assert scores.expected_binary_count_mae(1, Fraction(1, 2), Fraction(0)) == Fraction(
        1, 2
    )
    assert scores.expected_binary_count_mae(1, Fraction(1, 2), Fraction(1)) == Fraction(
        1, 2
    )
    assert scores.expected_binary_count_mae(1, Fraction(0), Fraction(0)) == 0
    assert scores.expected_binary_brier(p, p) == Fraction(4, 25)
    assert scores.expected_binary_brier(p, Fraction(0)) == Fraction(1, 5)
    # N=1 squared Hellinger maximizes (p*sqrt(q)+(1-p)*sqrt(1-q))^2.
    # For p=4/5, q=16/17 gives 17/25 versus 81/125 at truthful q=4/5.
    assert Fraction(17, 25) > Fraction(81, 125)
    with pytest.raises(ValueError, match="positive integer"):
        scores.expected_binary_count_mae(0, p, p)
    with pytest.raises(ValueError, match="positive integer"):
        scores.expected_binary_count_mae(True, p, p)


def test_swedish_zero_support_and_owner_controls() -> None:
    payload = (ROOT / scores.SWEDISH).read_bytes()
    cohort = (ROOT / scores.COHORT).read_bytes()
    result = scores.support_counts(payload, cohort)
    assert result["nearest_site"] == {
        "positive_count_zero_prediction_cells": 81,
        "affected_targets": 36,
        "affected_grains": 427,
    }
    for method in ("training_mean", "inverse_distance_squared"):
        assert result[method] == {
            "positive_count_zero_prediction_cells": 41,
            "affected_targets": 27,
            "affected_grains": 215,
        }
    assert result["clr_rbf_ridge"] == {
        "positive_count_zero_prediction_cells": 0,
        "affected_targets": 0,
        "affected_grains": 0,
    }
    reader = csv.DictReader(io.StringIO(payload.decode(), newline=""))
    rows = list(reader)

    def encode(changed: list[dict[str, str]]) -> bytes:
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=scores.COLUMNS)
        writer.writeheader()
        writer.writerows(changed)
        return output.getvalue().encode()

    with pytest.raises(ValueError, match="Duplicate"):
        scores.support_counts(encode(rows + [rows[0]]), cohort)
    changed = [dict(row) for row in rows]
    changed[0]["target_site_id"] = "foreign"
    with pytest.raises(ValueError, match="dataset/site"):
        scores.support_counts(encode(changed), cohort)
    changed = [dict(row) for row in rows]
    changed[0]["observed_count"] = str(int(changed[0]["observed_count"]) + 1)
    with pytest.raises(ValueError, match="counts differ"):
        scores.support_counts(encode(changed), cohort)
    changed = [dict(row) for row in rows]
    changed[0]["predicted_fraction"] = "NaN"
    with pytest.raises(ValueError, match="finite probability"):
        scores.support_counts(encode(changed), cohort)


def test_shared_chronology_term_removal_is_source_bound() -> None:
    result = scores.run(ROOT)
    retained = (
        ROOT / "reports/science/pollen-reconstruction/count-score-targets/report.json"
    )
    assert result == json.loads(retained.read_text())
    shared = result["shared_chronology"]
    assert shared["feasible_paths"] == 123480
    assert shared["scored_positive_count_paths"] == 123480
    assert shared["zero_count_refused_paths"] == 0
    assert len(shared["single_taxon_minima"]) == 48
    assert shared["all_single_minima_positive"]
    two = shared["omit_alnus_betula"]
    assert two["ridge_minus_nearest"]["numerator"] < 0
    margins = two["competitor_minus_nearest_at_path"]
    assert margins["clr_rbf_ridge"]["numerator"] < 0
    assert margins["training_mean"]["numerator"] > 0
    assert margins["inverse_distance_squared"]["numerator"] > 0


def test_changed_retained_bytes_are_refused(tmp_path: Path) -> None:
    source = tmp_path / "input.csv"
    source.write_bytes(b"changed")
    with pytest.raises(ValueError, match="identity differs"):
        scores._verified(source, scores.SWEDISH_SHA256)


def test_compiled_median_witness() -> None:
    checker = os.environ.get("BIJUX_LRA_FINITE_MEDIAN_CHECKER")
    if not checker:
        pytest.skip("Compiled finite-median checker not supplied")

    def check(observations: list[int], median: int) -> bool:
        result = subprocess.run(
            [checker],
            input=json.dumps({"observations": observations, "median": median}),
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.stdout.strip() in {"accepted", "rejected"}, result.stderr
        assert result.returncode == (0 if result.stdout.strip() == "accepted" else 1)
        return result.stdout.strip() == "accepted"

    # P(C=1)=1/5 on a common scale of five: median zero, truthful q=1.
    assert check([0, 0, 0, 0, 5], 0)
    assert not check([0, 0, 0, 0, 5], 1)
    assert all(check([0, 2], m) for m in (0, 1, 2))
    assert not check([], 0)
