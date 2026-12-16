"""Check the retained BÖKE point-age decisions with a caller-trusted checker."""

from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
import subprocess
from typing import Any

from .checked_binary64 import check_float_encodings


def _canonical_integer(value: int) -> dict[str, object]:
    """Represent a signed integer uniquely, with a nonnegative zero."""
    return {"negative": value < 0, "magnitude": abs(value)}


def check_bokesjon_points(
    raw: dict[str, Any],
    account: dict[str, Any],
    checker: Path,
    *,
    binary64_checker: Path | None = None,
) -> None:
    """Bind each point disposition to its source owner and window.

    When supplied, the binary64 checker also checks each captured float's
    represented rational. Python bit extraction and executable identity remain
    caller assumptions.
    """
    sites = [
        row["site"]
        for row in raw["rows"]
        if row["site"]["dataset"]["datasetid"] == 54001
    ]
    if (
        len(sites) != 1
        or account["window"] != [2700, 3200]
        or account["chronology_id"] != 38422
    ):
        raise ValueError("Bokesjon point check source identity or window differs")
    if (
        sites[0]["collectionunit"]["collectionunitid"] != 39241
        or sites[0]["collectionunit"]["dataset"]["datasetid"] != 54001
    ):
        raise ValueError("Bokesjon point check collection identity differs")
    source = sites[0]["collectionunit"]["dataset"]["samples"]
    if len(source) != 52 or len({row["sampleid"] for row in source}) != 52:
        raise ValueError("Bokesjon point check source owners differ")
    expected = {
        row["sampleid"]: [
            age for age in row["ages"] if age.get("chronologyid") == 38422
        ]
        for row in source
    }
    rows = account["age_accounting"]
    if [row["sample_id"] for row in rows] != [row["sampleid"] for row in source]:
        raise ValueError("Bokesjon point check owner roster differs")
    selected = [row["sample_id"] for row in rows if row["disposition"] == "in_window"]
    if (
        len(selected) != 3
        or selected != account["selected_sample_ids"]
        or account["unassignable_age_sample_ids"]
    ):
        raise ValueError("Bokesjon point check selected owners differ")
    before_account = deepcopy(account)
    before_source = deepcopy(source)
    before_expected = deepcopy(expected)
    float_witnesses: list[float] = []
    requests: list[dict[str, object]] = []
    for row in rows:
        matches = expected[row["sample_id"]]
        if len(matches) != 1 or row["selected_age_matches"] != matches:
            raise ValueError("Bokesjon point check age ownership differs")
        age = matches[0]
        point = age.get("age")
        if (
            age.get("agetype") != "Calibrated radiocarbon years BP"
            or type(point) not in (int, float)
            or age.get("ageyounger") is not None
            or age.get("ageolder") is not None
            or row["disposition"] not in ("in_window", "outside_window")
        ):
            raise ValueError("Bokesjon point check requires a known source point")
        if type(point) is float:
            float_witnesses.append(point)
        try:
            exact = Fraction(point)
        except (ValueError, OverflowError) as error:
            raise ValueError(
                "Bokesjon point check requires a finite source point"
            ) from error
        requests.append(
            {
                "numerator": exact.numerator,
                "denominator": exact.denominator,
                "lower": 2700,
                "upper": 3200,
                "selected": row["disposition"] == "in_window",
                "canonical": {
                    "numerator": _canonical_integer(exact.numerator),
                    "denominator": _canonical_integer(exact.denominator),
                    "lower": _canonical_integer(2700),
                    "upper": _canonical_integer(3200),
                },
            }
        )
    try:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(requests).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("Bokesjon point check could not run") from error
    if (
        result.returncode != 0
        or result.stdout != b"point-window-canonical-batch-accepted\n"
    ):
        raise ValueError("Bokesjon point check refused the audited dispositions")
    if binary64_checker is not None and float_witnesses:
        check_float_encodings(float_witnesses, binary64_checker)
    if (
        account != before_account
        or source != before_source
        or expected != before_expected
    ):
        raise ValueError("Bokesjon point check source or result changed")
