"""Construct a private, source-owned Solsø sample ledger."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .nordic_direct_pollen import AGE_WIDTH, TAXA, _is_direct_pollen_count


def build_rows(
    samples: list[dict[str, Any]],
    claims: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    selected_ids: set[str],
    core_names: dict[str, str],
    selected_claim_ids: dict[str, str],
) -> list[dict[str, Any]]:
    """Retain source counts and ages without imputing failed ages or absent counts."""
    by_id = {row["sample_id"]: row for row in samples}
    if len(by_id) != len(samples) or not selected_ids <= set(by_id):
        raise ValueError("Solsø sample ownership differs")
    ages: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for claim in claims:
        if claim["subject_id"] in by_id and claim["calibration_status"] == "calibrated":
            ages[claim["subject_id"]].append(claim)
    count: dict[str, int] = defaultdict(int)
    panel: dict[str, int] = defaultdict(int)
    present: set[str] = set()
    for obs in observations:
        sid = obs["sample_id"]
        if sid not in by_id:
            continue
        sample = by_id[sid]
        if (obs["dataset_id"], obs["collection_unit_id"]) != (
            sample["dataset_id"],
            sample["collection_unit_id"],
        ):
            raise ValueError("Solsø observation has wrong core owner")
        if not _is_direct_pollen_count(obs):
            continue
        present.add(sid)
        count[sid] += obs["source_value"]
        if obs["source_reported_name"] in TAXA:
            panel[sid] += obs["source_value"]
    rows = []
    for sample in samples:
        sid = sample["sample_id"]
        if (
            len(ages[sid]) != 1
            or sid not in present
            or sample["dataset_id"] not in core_names
        ):
            raise ValueError("Solsø sample age, core, or reported count unavailable")
        age = ages[sid][0]
        if (age["dataset_id"], age["collection_unit_id"]) != (
            sample["dataset_id"],
            sample["collection_unit_id"],
        ):
            raise ValueError("Solsø age claim has wrong core owner")
        selected = sid in selected_ids
        if selected and (
            age["comparability_status"] != "comparable"
            or selected_claim_ids.get(sid) != age["chronology_claim_id"]
        ):
            raise ValueError("Solsø selected age claim differs from held-out cohort")
        if not selected and age["comparability_status"] != "refused":
            raise ValueError("Solsø unselected age is not a documented refusal")
        rows.append(
            {
                "sample_id": sid,
                "dataset_id": sample["dataset_id"],
                "collection_unit_id": sample["collection_unit_id"],
                "core": core_names[sample["dataset_id"]],
                "depth_source_units": sample["source_depth"],
                "selected": selected,
                "chronology_id": age["chronology_id"],
                "chronology_claim_id": age["chronology_claim_id"],
                "point_bp": age["source_age_value"],
                "younger_bp": age["source_age_younger"],
                "older_bp": age["source_age_older"],
                "age_status": age["comparability_status"],
                "age_reason": age["admission_reason"],
                "bin_id": age["source_age_value"] // AGE_WIDTH if selected else None,
                "reported_pollen_grains": count[sid],
                "panel_grains": panel[sid],
            }
        )
    return rows
