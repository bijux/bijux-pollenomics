"""Compute exact pooled and equal-aliquot sensitivities on fixed panel support."""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from typing import Any

from .source import InputRows

DOMINANCE_THRESHOLD = Fraction(1, 2)


def summarize_window(aliquots: list[dict[str, Any]]) -> dict[str, Any]:
    """Use each admitted aliquot once and preserve unsupported removal contrasts."""
    result: dict[str, Any] = {
        "pooled_betula_nisp": None,
        "pooled_poaceae_nisp": None,
        "panel_nisp": None,
        "pooled_betula_fraction": None,
        "equal_aliquot_betula_fraction": None,
        "effective_aliquots": None,
        "dominant_sample_ids": [],
        "largest_panel_fraction": None,
        "majority_from_one_aliquot": None,
        "effective_age_cal_bp": None,
        "age_span_cal_bp": None,
        "drop_sample_id": None,
        "after_drop_betula_fraction": None,
        "after_drop_effective_age_cal_bp": None,
        "drop_betula_fraction_difference": None,
        "drop_effective_age_difference_years": None,
        "drop_status": "no_qualified_aliquot",
    }
    if not aliquots:
        return result
    owners = {(row["sample_id"], row["analysis_unit_id"]) for row in aliquots}
    if len(owners) != len(aliquots) or len({o[1] for o in owners}) != len(aliquots):
        raise ValueError("An alias or repeated physical aliquot cannot enter the pool")
    for row in aliquots:
        if any(
            type(row[name]) is not int or row[name] < 0
            for name in ("betula_nisp", "poaceae_nisp")
        ):
            raise ValueError("Pooling requires nonnegative integer native NISP")
    betula = [row["betula_nisp"] for row in aliquots]
    poaceae = [row["poaceae_nisp"] for row in aliquots]
    masses = [b + p for b, p in zip(betula, poaceae, strict=True)]
    if any(mass <= 0 for mass in masses):
        raise ValueError("An unavailable or all-zero panel cannot enter the pool")
    ages = [Fraction(str(row["source_age_cal_bp"])) for row in aliquots]
    mass = sum(masses)
    pooled = Fraction(sum(betula), mass)
    age_sum = sum(
        (weight * age for weight, age in zip(masses, ages, strict=True)), Fraction()
    )
    effective_age = age_sum / mass
    largest_count = max(masses)
    largest_fraction = Fraction(largest_count, mass)
    tied = [index for index, count in enumerate(masses) if count == largest_count]
    largest = min(tied, key=lambda index: aliquots[index]["sample_id"])
    result.update(
        pooled_betula_nisp=sum(betula),
        pooled_poaceae_nisp=sum(poaceae),
        panel_nisp=mass,
        pooled_betula_fraction=str(pooled),
        equal_aliquot_betula_fraction=str(
            sum(
                (Fraction(b, a) for b, a in zip(betula, masses, strict=True)),
                Fraction(),
            )
            / len(aliquots)
        ),
        effective_aliquots=str(Fraction(mass**2, sum(count**2 for count in masses))),
        dominant_sample_ids=sorted(aliquots[i]["sample_id"] for i in tied),
        largest_panel_fraction=str(largest_fraction),
        majority_from_one_aliquot=largest_fraction > DOMINANCE_THRESHOLD,
        effective_age_cal_bp=str(effective_age),
        age_span_cal_bp=str(max(ages) - min(ages)),
        drop_sample_id=aliquots[largest]["sample_id"],
        drop_status="one_aliquot_leaves_empty_panel",
    )
    remaining = mass - largest_count
    if remaining:
        change_pool = Fraction(sum(betula) - betula[largest], remaining)
        change_age = (age_sum - largest_count * ages[largest]) / remaining
        result.update(
            after_drop_betula_fraction=str(change_pool),
            after_drop_effective_age_cal_bp=str(change_age),
            drop_betula_fraction_difference=str(change_pool - pooled),
            drop_effective_age_difference_years=str(change_age - effective_age),
            drop_status="computed_on_remaining_literal_panel",
        )
    return result


def pool(inputs: InputRows) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Keep every declared window and refuse unmatched, duplicated or lost owners."""
    by_window: dict[tuple[int, int, int, int], list[dict[str, Any]]] = defaultdict(list)
    sample_rows, windows = [], []
    owners: set[tuple[int, int, int, int]] = set()
    admitted_units: set[tuple[int, int, int, int]] = set()
    for sample in sorted(
        inputs.samples,
        key=lambda row: (row["dataset_id"], row["sample_id"], row["chronology_id"]),
    ):
        key = (
            sample["dataset_id"],
            sample["collection_unit_id"],
            sample["chronology_id"],
            sample["sample_id"],
        )
        if key in owners:
            raise ValueError("A source sample membership was repeated")
        owners.add(key)
        row = dict(sample, count_contribution_fraction=None)
        sample_rows.append(row)
        if sample["status"] == "included_literal_panel":
            unit_key = (*key[:3], sample["analysis_unit_id"])
            if unit_key in admitted_units:
                raise ValueError(
                    "An alias or repeated physical aliquot cannot enter the pool"
                )
            admitted_units.add(unit_key)
            by_window[(*key[:3], sample["window_index"])].append(row)
    for recorded in inputs.windows:
        did, uid, index = (
            recorded["native_dataset_id"],
            recorded["native_collection_unit_id"],
            recorded["window_index"],
        )
        for side in ("reference", "alternative"):
            cid = recorded[f"{side}_chronology_id"]
            aliquots = by_window.pop((did, uid, cid, index), [])
            if len(aliquots) != recorded[f"{side}_samples"]:
                raise ValueError(
                    "Pooled window no longer has the frozen sample support"
                )
            summary = summarize_window(aliquots)
            windows.append(
                {
                    "dataset_id": did,
                    "collection_unit_id": uid,
                    "chronology_id": cid,
                    "window_index": index,
                    "younger_cal_bp": recorded["younger_cal_bp"],
                    "older_cal_bp_exclusive": recorded["older_cal_bp_exclusive"],
                    "aliquots": len(aliquots),
                    "status": "computed_literal_panel"
                    if aliquots
                    else "no_qualified_aliquot",
                    "terrestrial_fraction_status": "unavailable_original_sum",
                    "time_weighted_status": "unavailable_measured_time_support",
                    **summary,
                }
            )
            for row in aliquots:
                row["count_contribution_fraction"] = str(
                    Fraction(
                        row["betula_nisp"] + row["poaceae_nisp"], summary["panel_nisp"]
                    )
                )
    if by_window:
        raise ValueError(
            "An included native aliquot is outside the frozen window domain"
        )
    return windows, sample_rows
