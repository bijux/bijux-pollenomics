"""Exercise coverage bounds against the pinned protocol and Wald implementation."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import numpy as np
import pytest

from bijux_pollenomics_dev.lra_validation import wald_coverage_bounds as bounds
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)

ROOT = Path(__file__).resolve().parents[4]


@pytest.mark.timeout(60)
def test_retained_wald_cases_with_compiled_checker() -> None:
    selected = os.environ.get("BIJUX_LRA_REVEALS_WALD_COVERAGE_CHECKER")
    if not selected:
        pytest.skip("Compiled REVEALS Wald coverage checker was not selected")
    report = bounds.coverage_bounds(ROOT, Path(selected))
    cases = report["cases"]
    assert report["taxon"] == "Alnus.glutinosa"
    assert len(report["site_ids"]) == 6
    zero = cases[bounds.RARE_CASE]
    assert sum(site["effort"] for site in zero["sites"]) == 10404
    assert (zero["upperNumerator"], zero["upperDenominator"]) == (47750392, 100000000)
    wrong = cases[bounds.WRONG_RESPONSE_CASE]
    assert (wrong["upperNumerator"], wrong["upperDenominator"]) == (1016709, 100000000)
    assert Fraction(wrong["wald_squared_threshold_upper"]) < Fraction(1, 25)
    accepted = {
        "zero": zero,
        "moment": {
            key: wrong[key]
            for key in (
                "varianceNumerator",
                "varianceDenominator",
                "gapNumerator",
                "gapDenominator",
                "upperNumerator",
                "upperDenominator",
            )
        },
    }
    for case in accepted:
        invalid = deepcopy(accepted)
        invalid[case]["upperNumerator"] -= 1
        result = subprocess.run(
            [selected],
            input=json.dumps(invalid).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )
        assert (result.returncode, result.stdout) == (1, b"rejected\n")


def test_retained_zero_focal_count_collapses_the_actual_wald_interval() -> None:
    protocol = json.loads((ROOT / bounds.PROTOCOL).read_bytes())
    source = ROOT / bounds.PROTOCOL.with_name("actual-multinomial-draws.jsonl")
    groups: dict[bool, list[list[int]]] = {}
    with source.open() as records:
        for line in records:
            row = json.loads(line)
            if row["case"] != bounds.RARE_CASE:
                continue
            counts = row["site_counts"]
            groups.setdefault(any(site[0] > 0 for site in counts), counts)
            if len(groups) == 2:
                break
    assert set(groups) == {False, True}
    for present, counts in groups.items():
        shape = np.shape(counts)
        result = fixed_site_cover_covariance(
            np.asarray(counts),
            np.asarray(protocol["fixed_deposition"]),
            np.asarray(protocol["source_ppe"]),
            np.zeros((shape[1], shape[1])),
            taxon_measured=np.ones(shape, dtype=bool),
        )
        if present:
            assert result.cover[0] > 0
            assert result.standard_error[0] > 0
        else:
            assert result.cover[0] == result.standard_error[0] == 0
            assert all(value == 0 for value in result.total_covariance[0])


def test_correct_response_cannot_support_the_misspecified_gap() -> None:
    with pytest.raises(ValueError, match="no certified positive concentration gap"):
        bounds._moment_payload(
            [[Fraction(1), Fraction(1)]],
            [Fraction(1, 10), Fraction(9, 10)],
            [10],
            0,
            Fraction(1),
        )
