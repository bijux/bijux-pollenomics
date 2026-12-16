"""Check adjacent sampled ages against an exact, caller-trusted checker."""

from copy import deepcopy
from fractions import Fraction
import json
from math import lcm
from pathlib import Path
import subprocess
from typing import Any

from .sampled_age_depth import summarize


def check_sampled_order(
    document: dict[str, Any], account: dict[str, Any], checker: Path
) -> bool:
    """Verify complete comparable source points; leave unresolved accounts unresolved.

    Source identity, the full owner roster and their source values are checked by
    rederiving the account. The checker establishes only exact pair comparisons;
    it does not authenticate source data or establish chronology uncertainty.
    A single owner is vacuously ordered but has no checked comparison and
    returns False without launching a checker.
    """
    before_document = deepcopy(document)
    before_account = deepcopy(account)
    if summarize(document) != account:
        raise ValueError("Sampled order source or account differs")
    if account["order_status"] in ("unknown_support", "ambiguous_depth"):
        return False
    rows = account["owners"]
    if len(rows) < 2:
        return False
    inversions = []
    ties = 0
    for a, b in zip(rows, rows[1:], strict=False):
        values = [
            Fraction(a["native_depth"]),
            Fraction(b["native_depth"]),
            Fraction(a["point_age_bp"]),
            Fraction(b["point_age_bp"]),
        ]
        denominator = lcm(*(value.denominator for value in values))
        encoded = [
            value.numerator * (denominator // value.denominator) for value in values
        ]
        if denominator.bit_length() > 4096 or any(
            abs(v).bit_length() > 4096 for v in encoded
        ):
            raise ValueError("Sampled order exact comparison exceeds resource limit")
        relation = 0 if values[2] < values[3] else 1 if values[2] == values[3] else 2
        if relation == 1:
            ties += 1
        elif relation == 2:
            inversions.append(
                {
                    "shallower_sample_id": a["sample_id"],
                    "deeper_sample_id": b["sample_id"],
                }
            )
        request = dict(zip(("depthA", "depthB", "ageA", "ageB"), encoded, strict=True))
        request.update(denominator=denominator, relation=relation)
        try:
            result = subprocess.run(
                [str(checker)],
                input=json.dumps(request).encode(),
                capture_output=True,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ValueError("Sampled order checker could not run") from error
        if result.returncode != 0 or result.stdout != b"accepted\n":
            raise ValueError("Sampled order checker refused comparison")
    if (
        account["adjacent_comparisons"] != len(rows) - 1
        or account["equal_age_pairs"] != ties
        or account["inversions"] != inversions
        or document != before_document
        or account != before_account
    ):
        raise ValueError("Sampled order account or source changed")
    return True
