"""Bind conditional selection stability to the retained development report."""

from __future__ import annotations

from dataclasses import asdict
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from .stability import Key, assess

REPORT = "docs/report/pollen-reconstruction/author-lra-constrained/development-setting-selection/report.json"
REPORT_SHA256 = "a7d320143996c5830bda8b0a5a21547003e8f770b356c74ea8d18e6ad76727ac"
PROTOCOL = "reports/science/development-setting-selection/protocol.json"
PROTOCOL_SHA256 = "e0e65bb33409ff355317ce14b07fc504c11fb10d1c0fdff2e5b6d7006c9090c2"
SELECTOR = "reports/science/development-setting-selection/source/choice.py"
SELECTOR_SHA256 = "d3f40cf93af157cba6971d79404485834a003fd64d43c7a72bba690c0899d2e9"
SOURCE_EPOCH = "d9418b5fa1f8fc828b900b2927dd5a208ce255b6"


def retained_stability(root: Path) -> dict[str, Any]:
    """Read one pinned report snapshot and assess its declared choice roster.

    Digest binding identifies this retained report, not the source correctness,
    the original selection execution, or the distribution of estimation error.
    """
    raw = (root / REPORT).read_bytes()
    if hashlib.sha256(raw).hexdigest() != REPORT_SHA256:
        raise ValueError("development selection report identity differs")
    protocol_raw = (root / PROTOCOL).read_bytes()
    selector_raw = (root / SELECTOR).read_bytes()
    if (
        hashlib.sha256(protocol_raw).hexdigest() != PROTOCOL_SHA256
        or hashlib.sha256(selector_raw).hexdigest() != SELECTOR_SHA256
    ):
        raise ValueError("development selector or protocol identity differs")
    report = json.loads(raw)
    protocol = json.loads(protocol_raw)
    selector_records = [
        item for item in protocol["execution_sources"] if item["path"] == "choice.py"
    ]
    if (
        len(selector_records) != 1
        or selector_records[0]["sha256"] != SELECTOR_SHA256
        or selector_records[0]["bytes"] != len(selector_raw)
        or report["catalogue"] != protocol["catalogue"]
        or report["records"] != protocol["records"]
        or report["groups"] != protocol["groups"]
        or report["taxa"] != protocol["taxa"]
        or report["selection_rule"] != protocol["selection_rule"]
    ):
        raise ValueError("retained protocol or selector differs")
    if report["source_epoch"] != SOURCE_EPOCH:
        raise ValueError("development selection source epoch differs")
    catalogue = {
        (row["candidate_id"], row["spatial_id"]): row for row in report["catalogue"]
    }
    if len(catalogue) != len(report["catalogue"]):
        raise ValueError("duplicate declared candidate identities")
    choices = report["choices"]
    if (
        len(choices) != 15
        or len({row["outer_target"] for row in choices}) != 15
        or {row["outer_target"] for row in choices} != set(protocol["records"])
    ):
        raise ValueError("retained outer-target roster differs")
    results = []
    for choice in choices:
        ranking = choice["ranking"]
        rows = {(row["candidate_id"], row["spatial_id"]): row for row in ranking}
        if len(rows) != len(ranking) or set(rows) != set(catalogue):
            raise ValueError("ranking differs from declared candidate roster")
        scores: dict[Key, Fraction] = {}
        groups: dict[Key, Key] = {}
        for key, row in rows.items():
            declared = catalogue[key]
            if row["status"] == "complete":
                value = row["mean_inner_total_variation"]
                if (
                    row["complete_inner_predictions"] != 14
                    or row["expected_inner_targets"] != 14
                    or type(value) is not float
                    or not math.isfinite(value)
                    or row["source_candidate_id"] != declared["source_candidate_id"]
                    or row["eligibility"] != declared["eligibility"]
                ):
                    raise ValueError("invalid complete inner-score row")
                scores[key] = Fraction.from_float(value)
                groups[key] = (row["source_candidate_id"], row["spatial_id"])
            elif row["status"] == "prerequisite_refused":
                if (
                    declared["eligibility"] != "prerequisite_refused"
                    or row["mean_inner_total_variation"] is not None
                ):
                    raise ValueError("refused candidate has a score")
            else:
                raise ValueError("unsupported retained candidate status")
        result = assess(scores, groups)
        selected = choice["selected_pair"]
        if (
            choice["status"] != "selected"
            or selected["source_candidate_id"]
            != catalogue[result.winner]["source_candidate_id"]
            or result.winner
            != (
                selected["candidate_id"],
                selected["spatial_id"],
            )
        ):
            raise ValueError("retained selected pair disagrees with ranking")
        row = asdict(result)
        for field in ("radius", "change_epsilon"):
            if row[field] is not None:
                row[field] = str(row[field])
        for field in ("tie_scores", "change_scores"):
            row[field] = [(list(pair), str(value)) for pair, value in row[field]]
        results.append(
            {
                "outer_target": choice["outer_target"],
                "complete_groups": [
                    {"pair": list(key), "source_group": list(groups[key])}
                    for key in sorted(scores)
                ],
                "refused_pairs": [list(key) for key in sorted(set(rows) - set(scores))],
                **row,
            }
        )
    return {
        "schema_version": "development-selection-score-box-stability.v1",
        "report_sha256": REPORT_SHA256,
        "protocol_sha256": PROTOCOL_SHA256,
        "selector_sha256": SELECTOR_SHA256,
        "source_epoch": SOURCE_EPOCH,
        "historical_replay_status": "not_requalified",
        "assumptions": "represented scores in [0,1]; common absolute radius; equal perturbations for declared source aliases; other groups independent",
        "choices": results,
    }
