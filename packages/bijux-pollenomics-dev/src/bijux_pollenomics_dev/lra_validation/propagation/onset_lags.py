"""Check synthetic onset brackets and directed-edge lag ranges."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
from typing import Any

PROPAGATION_SHA256 = "c184576dca6b16896828f0e11132f7559a06e530d78d76a351da7b2cf2dd3a04"
CHANGE_TIME_SHA256 = "6ea16822d8eb3f72d10af1b3bfc2548ba18e3f8ebbf0285d0175b1284472cd32"


@dataclass(frozen=True)
class Bracket:
    """Inclusive integer BP onset support, conditional on observed samples."""

    lower: int
    upper: int
    observation_ids: frozenset[str]


def _integer(value: object) -> int:
    if type(value) is int:
        return value
    if type(value) is float and math.isfinite(value) and value.is_integer():
        return int(value)
    raise ValueError("A finite integer year is required")


def bracket(samples: list[dict[str, Any]]) -> Bracket:
    """Find the exact bracket under independent sample ages and perfect detection.

    More BP means earlier. Positive observation age must not exceed onset;
    negative observation age must strictly exceed onset. Missing chronology,
    missing polarities, duplicates and inconsistent brackets are refused.
    """
    if not samples:
        raise ValueError("Missing samples")
    positive: list[int] = []
    negative: list[int] = []
    identities: set[str] = set()
    for sample in samples:
        identity = sample.get("observation_id")
        if type(identity) is not str or not identity or identity in identities:
            raise ValueError("Missing or duplicate sample identity")
        identities.add(identity)
        low, high = _integer(sample.get("younger_bp")), _integer(sample.get("older_bp"))
        if low < 0 or low > high:
            raise ValueError("Invalid sample age interval")
        value = sample.get("value")
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or value < 0
            or (isinstance(value, float) and not math.isfinite(value))
        ):
            raise ValueError("Missing or invalid count")
        if value > 0:
            positive.append(low)
        else:
            negative.append(high)
    if not positive or not negative:
        raise ValueError("Missing positive or negative bracket")
    lo, hi = max(positive), min(negative) - 1
    if lo > hi:
        raise ValueError("Inconsistent observations under the declared model")
    return Bracket(lo, hi, frozenset(identities))


def _read(path: Path, expected: str) -> dict[str, Any]:
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("Synthetic source report identity differs")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Synthetic source report shape differs")
    return value


def inspect(repository: Path, checker: str) -> dict[str, object]:
    """Bind the actual directed-edge roster to a certified integer support.

    Both reports are selected by digest; temporal onset is a hypothetical
    perfect-detection model, not a physical route or a measured onset.
    """
    root = repository.resolve()
    graph = _read(
        root / "docs/report/synthetic-validation/propagation/report.json",
        PROPAGATION_SHA256,
    )
    change = _read(
        root / "docs/report/synthetic-validation/change-time/report.json",
        CHANGE_TIME_SHA256,
    )
    if (
        graph.get("schema_version") != "pollenomics-synthetic-propagation.v1"
        or change.get("schema_version") != "pollenomics-synthetic-change-time.v1"
    ):
        raise ValueError("Synthetic report schema differs")
    dense = [
        row for row in change["cases"] if row["case_id"] == "dense-reported_positive_v1"
    ]
    if (
        len(dense) != 1
        or dense[0]["threshold_profile_id"] != "reported_positive_v1"
        or dense[0]["output"]["reason_code"] != "first_observed_sample_selected"
    ):
        raise ValueError("Change-time source case differs")
    dense_support = bracket(dense[0]["native_samples"])
    nodes: dict[str, Bracket] = {}
    for entry in graph["derivations"]:
        event = entry["output"]["event"]
        if event is None:
            if entry["output"]["reason_code"] != "chronology_unresolved":
                raise ValueError("Unexpected source refusal")
            continue
        if (
            entry["contract_status"] != "passed"
            or event["threshold_profile_id"] != "reported_positive_v1"
        ):
            raise ValueError("Source event qualification differs")
        key = event["event_id"]
        if key in nodes:
            raise ValueError("Duplicate event identity")
        nodes[key] = bracket(entry["native_samples"])
    cases: list[dict[str, object]] = []
    identities: set[tuple[str, str]] = set()
    reversals = guarantees = 0
    for scenario in graph["scenarios"]:
        sid = scenario["scenario"]["scenario_id"]
        limit = _integer(scenario["scenario"]["maximum_lag_years"])
        if limit < 0:
            raise ValueError("Invalid lag limit")
        for edge in scenario["directed_candidates"]:
            identity = (sid, edge["edge_id"])
            if identity in identities or not edge["directional_arrow_allowed"]:
                raise ValueError("Duplicate or non-directed source edge")
            identities.add(identity)
            a, b = nodes[edge["source_event_id"]], nodes[edge["target_event_id"]]
            if a.observation_ids & b.observation_ids:
                raise ValueError("The declared independent pair shares observations")
            minimum, maximum = a.lower - b.upper, a.upper - b.lower
            reversal = minimum < 0
            guaranteed = minimum >= 0 and maximum <= limit
            reversals += reversal
            guarantees += guaranteed
            cases.append(
                {
                    "sourceLower": a.lower,
                    "sourceUpper": a.upper,
                    "targetLower": b.lower,
                    "targetUpper": b.upper,
                    "minimum": minimum,
                    "maximum": maximum,
                    "limit": limit,
                    "reversal": reversal,
                    "guaranteed": guaranteed,
                }
            )
    if not cases or len(cases) > 256:
        raise ValueError("Synthetic edge roster is empty or outside checker scope")
    completed = subprocess.run(
        [checker],
        input=json.dumps({"cases": cases}),
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    if completed.returncode != 0 or completed.stdout.strip() != "onset-lag-accepted":
        raise ValueError("Onset lag checker refused the represented edge roster")
    return {
        "propagation_sha256": PROPAGATION_SHA256,
        "change_time_sha256": CHANGE_TIME_SHA256,
        "change_time_bracket": (dense_support.lower, dense_support.upper),
        "edge_count": len(cases),
        "reversal_possible": reversals,
        "guaranteed_within_limit": guarantees,
    }
