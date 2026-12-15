"""Shadow-check the BÖKE native point-age membership without interval inference."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    summarize_age_membership,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.source_reading import (
    read_dataset,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.taxa.native import (
    audit_native_window,
)

_SOURCE = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json")
_SHA256 = "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134"


def _check(executable: Path, request: object) -> bool:
    result = subprocess.run(
        [str(executable)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if (result.returncode, result.stdout) not in (
        (0, b"accepted\n"),
        (1, b"rejected\n"),
    ):
        pytest.fail("Exact point checker failed or returned an invalid response")
    return result.returncode == 0


def test_bokesjon_native_point_membership_shadow() -> None:
    selected_checker = os.environ.get("BIJUX_LRA_AGE_CHECKER")
    if selected_checker is None:
        pytest.skip("Compiled Lean checker was not selected")
    executable = Path(selected_checker)
    if hashlib.sha256(_SOURCE.read_bytes()).hexdigest() != _SHA256:
        pytest.fail("Pinned BÖKE public source part differs")
    raw = read_dataset(_SOURCE, 54001)
    samples: list[dict[str, Any]] = raw["rows"][0]["site"]["collectionunit"]["dataset"][
        "samples"
    ]
    audit = audit_native_window(
        raw,
        dataset_id=54001,
        collection_unit_id=39241,
        chronology_id=38422,
        window=(2700, 3200),
    )
    if len(samples) != 52 or len(audit["selected_sample_ids"]) != 3:
        pytest.fail("BÖKE source owner or point-selected count differs")
    if audit["unassignable_age_sample_ids"]:
        pytest.fail("BÖKE point-age accounting includes unassignable owners")
    membership = summarize_age_membership(audit)
    if (
        len(membership["point_selected_sample_ids"]) != 3
        or len(membership["marginal_unknown_sample_ids"]) != 52
        or membership["marginal_overlap_sample_ids"]
        or membership["marginal_outside_sample_ids"]
    ):
        pytest.fail("BÖKE point or unknown marginal membership differs")
    source = {row["sampleid"]: row for row in samples}
    records = audit["age_accounting"]
    if len(source) != 52 or len(records) != 52:
        pytest.fail("BÖKE owner accounting differs")
    seen_branches: set[str] = set()
    for record in records:
        sample = source[record["sample_id"]]
        matches = [age for age in sample["ages"] if age.get("chronologyid") == 38422]
        if len(matches) != 1 or record["selected_age_matches"] != matches:
            pytest.fail("BÖKE source-to-audit point correspondence differs")
        age = matches[0]
        if age.get("ageyounger") is not None or age.get("ageolder") is not None:
            pytest.fail("BÖKE source age bounds are not both absent")
        point = Fraction(age["age"])
        disposition = record["disposition"]
        if disposition not in ("in_window", "outside_window"):
            pytest.fail("BÖKE point disposition is unsupported")
        request = {
            "numerator": point.numerator,
            "denominator": point.denominator,
            "lower": 2700,
            "upper": 3200,
            "selected": disposition == "in_window",
        }
        if not _check(executable, request):
            pytest.fail("Exact point checker rejected a BÖKE audit disposition")
        branch = "selected" if disposition == "in_window" else "excluded"
        if branch not in seen_branches:
            result = subprocess.run(
                [str(executable)],
                input=json.dumps(request | {"output": "branch"}).encode(),
                capture_output=True,
                timeout=15,
                check=False,
            )
            assert (result.returncode, result.stdout) == (0, (branch + "\n").encode())
            seen_branches.add(branch)
    assert seen_branches == {"selected", "excluded"}

    for request in (
        {
            "numerator": 2700,
            "denominator": 1,
            "lower": 2700,
            "upper": 3200,
            "selected": False,
        },
        {
            "numerator": 3200,
            "denominator": 1,
            "lower": 2700,
            "upper": 3200,
            "selected": True,
        },
        {
            "numerator": 2700,
            "denominator": 0,
            "lower": 2700,
            "upper": 3200,
            "selected": True,
        },
        {
            "numerator": 2700,
            "denominator": 1,
            "lower": 3200,
            "upper": 2700,
            "selected": True,
        },
    ):
        if _check(executable, request):
            pytest.fail("Exact point checker accepted an invalid boundary request")


@pytest.mark.parametrize(
    ("point", "younger", "older", "expected"),
    [
        (2700, 2699, 2700, "overlap"),
        (2700, 2700, 2700, "overlap"),
        (3200, 3200, 3200, "outside"),
        (2700, None, None, "unknown"),
        (2700, 2701, 2699, "unknown"),
    ],
)
def test_synthetic_interval_edges_remain_distinct_from_points(
    point: int, younger: int | None, older: int | None, expected: str
) -> None:
    age = {
        "chronologyid": 1,
        "agetype": "Calibrated radiocarbon years BP",
        "age": point,
        "ageyounger": younger,
        "ageolder": older,
    }
    valid_point = younger is None or younger <= point
    valid_point = valid_point and (older is None or point <= older)
    account = {
        "window": [2700, 3200],
        "chronology_id": 1,
        "age_accounting": [{"sample_id": 1, "selected_age_matches": [age]}],
        "selected_sample_ids": [1] if valid_point and 2700 <= point < 3200 else [],
    }
    membership = summarize_age_membership(account)
    assert membership["sample_dispositions"][0]["marginal_status"] == expected
