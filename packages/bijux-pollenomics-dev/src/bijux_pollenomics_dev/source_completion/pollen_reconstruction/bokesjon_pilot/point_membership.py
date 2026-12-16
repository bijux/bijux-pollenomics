"""Check the retained BÖKE point-age decisions with a caller-trusted checker."""

from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
import subprocess
from typing import Any

from .checked_binary64 import check_float_encodings


def _same_typed(left: Any, right: Any) -> bool:
    """Compare JSON-shaped snapshots without equating integer and float identities."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            _same_typed(left[key], right[key]) for key in left
        )
    if isinstance(left, list):
        return len(left) == len(right) and all(
            _same_typed(a, b) for a, b in zip(left, right, strict=True)
        )
    return bool(left == right)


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
    if any(
        row["site"]["dataset"]["datasetid"] == 54001
        and type(row["site"]["dataset"]["datasetid"]) is not int
        for row in raw["rows"]
    ):
        raise ValueError("Bokesjon point check source dataset identity differs")
    sites = [
        row["site"]
        for row in raw["rows"]
        if type(row["site"]["dataset"]["datasetid"]) is int
        and row["site"]["dataset"]["datasetid"] == 54001
    ]
    if (
        len(sites) != 1
        or type(sites[0].get("siteid")) is not int
        or sites[0]["siteid"] != 28872
        or not _same_typed(account["window"], [2700, 3200])
        or type(account["chronology_id"]) is not int
        or account["chronology_id"] != 38422
    ):
        raise ValueError("Bokesjon point check source identity or window differs")
    if (
        type(sites[0]["collectionunit"]["collectionunitid"]) is not int
        or sites[0]["collectionunit"]["collectionunitid"] != 39241
        or type(sites[0]["collectionunit"]["dataset"]["datasetid"]) is not int
        or sites[0]["collectionunit"]["dataset"]["datasetid"] != 54001
    ):
        raise ValueError("Bokesjon point check collection identity differs")
    source = sites[0]["collectionunit"]["dataset"]["samples"]
    if (
        len(source) != 52
        or any(
            type(row["sampleid"]) is not int or row["sampleid"] <= 0 for row in source
        )
        or len({row["sampleid"] for row in source}) != 52
        or any(
            age.get("chronologyid") == 38422
            and type(age.get("chronologyid")) is not int
            for row in source
            for age in row["ages"]
        )
    ):
        raise ValueError("Bokesjon point check source owners differ")
    expected = {
        row["sampleid"]: [
            age for age in row["ages"] if age.get("chronologyid") == 38422
        ]
        for row in source
    }
    rows = account["age_accounting"]
    if any(type(row["sample_id"]) is not int for row in rows) or [
        row["sample_id"] for row in rows
    ] != [row["sampleid"] for row in source]:
        raise ValueError("Bokesjon point check owner roster differs")
    selected = [row["sample_id"] for row in rows if row["disposition"] == "in_window"]
    if (
        len(selected) != 3
        or any(type(owner) is not int for owner in account["selected_sample_ids"])
        or selected != account["selected_sample_ids"]
        or account["unassignable_age_sample_ids"]
    ):
        raise ValueError("Bokesjon point check selected owners differ")
    before_account = deepcopy(account)
    before_source = deepcopy(raw)
    before_expected = deepcopy(expected)
    float_witnesses: list[float] = []
    requests: list[dict[str, object]] = []
    for row in rows:
        matches = expected[row["sample_id"]]
        if len(matches) != 1 or not _same_typed(row["selected_age_matches"], matches):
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
        not _same_typed(account, before_account)
        or not _same_typed(raw, before_source)
        or type(sites[0].get("siteid")) is not int
        or sites[0]["siteid"] != 28872
        or type(sites[0]["dataset"]["datasetid"]) is not int
        or sites[0]["dataset"]["datasetid"] != 54001
        or type(sites[0]["collectionunit"]["collectionunitid"]) is not int
        or sites[0]["collectionunit"]["collectionunitid"] != 39241
        or type(sites[0]["collectionunit"]["dataset"]["datasetid"]) is not int
        or sites[0]["collectionunit"]["dataset"]["datasetid"] != 54001
        or expected != before_expected
    ):
        raise ValueError("Bokesjon point check source or result changed")
