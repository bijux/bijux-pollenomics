"""Compare actual finite path assignments with the compiled shared-age checker."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics.analysis.propagation.candidates import (
    CandidatePropagationScenario,
)
from bijux_pollenomics.analysis.propagation.network import PhenomenonEvent
from bijux_pollenomics_dev.lra_validation.joint_propagation import evaluate_joint_path

from .test_joint_propagation import _event


def _exact_ratio(value: object) -> tuple[int, int]:
    """Preserve supported built-in numeric values without a binary64 coercion."""
    if type(value) is int:
        if value.bit_length() > 4096:
            raise ValueError("integer age exceeds checker encoding limit")
        return value, 1
    if type(value) is float and math.isfinite(value):
        return value.as_integer_ratio()
    raise ValueError("checker supports only finite built-in integer or float ages")


def _request(
    path: list[PhenomenonEvent], assignment: Mapping[str, object]
) -> dict[str, Any]:
    if set(assignment) != {event.event_id for event in path}:
        raise ValueError("assignment must cover the exact event identities")
    ratios = [_exact_ratio(assignment[event.event_id]) for event in path]
    scale = math.lcm(*(denominator for _, denominator in ratios))
    return {
        "scale": scale,
        "points": [
            {
                "observation": observation,
                "claim": event.chronology_claim_id,
                "age": numerator * (scale // denominator),
            }
            for event, (numerator, denominator) in zip(path, ratios, strict=True)
            for observation in event.observation_ids
        ],
    }


def test_exact_age_bridge_preserves_builtin_values_and_refuses_others() -> None:
    assert _exact_ratio(2**53 + 1) == (2**53 + 1, 1)
    assert _exact_ratio(0.25) == (1, 4)
    assert _exact_ratio(math.nextafter(0.0, 1.0)) == (1, 2**1074)
    for value in (True, float("nan"), float("inf"), "1", 2**4097):
        with pytest.raises(ValueError):
            _exact_ratio(value)


def test_compiled_shared_age_checker_matches_joint_path() -> None:
    selected = os.environ.get("BIJUX_LRA_PROPAGATION_AGE_CHECKER")
    if selected is None:
        pytest.skip("Compiled shared age checker was not selected")
    checker = Path(selected)
    first = _event(("first", "first", "NO", 0, 5500, 5601, "first"))
    middle = _event(("middle", "middle", "SE", 25, 5550, 5550, "middle"))
    last = _event(("last", "last", "FI", 50, 5500, 5601, "last"))
    alias = replace(
        last,
        observation_ids=first.observation_ids,
        chronology_claim_id=first.chronology_claim_id,
    )
    overlapping = replace(alias, observation_ids=(*first.observation_ids, "confirm"))
    distinct_claim = replace(alias, chronology_claim_id="other-claim")
    scenario = CandidatePropagationScenario("synthetic", 100, 100)
    for path, ages, accepted, status in (
        ([first, middle, alias], [5600.25, 5550, 5500], False, None),
        ([first, middle, overlapping], [5600.25, 5550, 5500], False, None),
        ([first, middle, distinct_claim], [5600.25, 5550, 5500], True, "robust"),
        ([first, middle, last], [5600.25, 5550, 5500], True, "robust"),
        ([first, middle, alias], [5550, 5550, 5550], True, "impossible"),
    ):
        assignment = {
            event.event_id: age for event, age in zip(path, ages, strict=True)
        }
        payload = _request(path, assignment)
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (result.returncode, result.stdout) == (
            (0, b"accepted\n") if accepted else (1, b"rejected\n")
        )
        if accepted:
            assert (
                evaluate_joint_path(
                    path, [assignment], scenario=scenario, complete=True
                )["status"]
                == status
            )
        else:
            with pytest.raises(ValueError, match="conflicting assigned ages"):
                evaluate_joint_path(
                    path, [assignment], scenario=scenario, complete=True
                )
    result = subprocess.run(
        [str(checker)],
        input=b'{"scale":0,"points":[]}',
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert (result.returncode, result.stdout) == (1, b"rejected\n")
    # Adjacent large integer ages must remain distinct, even when binary64
    # would map them to the same float.
    wide_first = replace(first, younger_bp=2**53, older_bp=2**53 + 4)
    wide_alias = replace(alias, younger_bp=2**53, older_bp=2**53 + 4)
    wide_path = [wide_first, wide_alias]
    wide_ages = {wide_first.event_id: 2**53 + 1, wide_alias.event_id: 2**53}
    assert float(2**53 + 1) == float(2**53)
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(_request(wide_path, wide_ages)).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert (result.returncode, result.stdout) == (1, b"rejected\n")
    with pytest.raises(ValueError, match="exactly representable"):
        evaluate_joint_path(wide_path, [wide_ages], scenario=scenario, complete=True)
