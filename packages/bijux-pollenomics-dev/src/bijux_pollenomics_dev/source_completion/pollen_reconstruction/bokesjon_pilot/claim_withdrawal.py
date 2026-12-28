"""Reassess the published Bökesjön count under controlled evidence withdrawal."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from typing import Any

from . import sample_contributions
from .ancient_three_taxon import OWNERS, TAXA, TAXON_IDS
from .point_membership import _same_typed
from .taxa.native import audit_native_window

SOURCE_ROOT = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads")
REPORTED_TOTAL = 769
WINDOW = sample_contributions.WINDOW


def _audit(raw: dict[str, Any], window: tuple[int, int]) -> dict[str, Any]:
    _, _, _, dataset, unit, chronology = sample_contributions.SOURCES["BOKE"]
    account = audit_native_window(
        raw,
        dataset_id=dataset,
        collection_unit_id=unit,
        chronology_id=chronology,
        window=window,
    )
    if account["site_id"] != 28872:
        raise ValueError("Bökesjön claim source site differs")
    return account


def _count_rows(account: dict[str, Any]) -> list[dict[str, Any]]:
    owners = account["selected_sample_ids"]
    panels: dict[str, list[int]] = {}
    for name, taxon in zip(TAXA, TAXON_IDS, strict=True):
        rows = [
            row
            for row in account["taxon_axis"]
            if (row["native_label"], row["taxon_id"]) == (name, taxon)
        ]
        if len(rows) != 1:
            raise ValueError("Bökesjön claim taxon identity differs")
        cells = rows[0]["cells"]
        if [c["sample_id"] for c in cells] != owners or any(
            c["state"] != "reported_positive"
            or type(c["count"]) is not int
            or c["count"] <= 0
            for c in cells
        ):
            raise ValueError("Bökesjön claim requires each literal positive count")
        panels[name] = [c["count"] for c in cells]
    return [
        {
            "sample_id": owner,
            "point_age_cal_bp": next(
                age["selected_age_matches"][0]["age"]
                for age in account["age_accounting"]
                if age["sample_id"] == owner
            ),
            "counts": {name: panels[name][index] for name in TAXA},
            "grains": sum(panels[name][index] for name in TAXA),
        }
        for index, owner in enumerate(owners)
    ]


def _read_source(repository: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    name, size, digest, dataset, unit, chronology = sample_contributions.SOURCES["BOKE"]
    source = SOURCE_ROOT / name
    protocol = sample_contributions.PROTOCOL
    protocol_bytes = (repository / protocol).read_bytes()
    if (
        hashlib.sha256(protocol_bytes).hexdigest()
        != sample_contributions.PROTOCOL_SHA256
    ):
        raise ValueError("Bökesjön claim protocol identity differs")
    declared = json.loads(protocol_bytes)
    identity = {
        "dataset_id": dataset,
        "site_id": 28872,
        "collection_unit_id": unit,
        "chronology_id": chronology,
    }
    if (
        declared["window_cal_bp"] != list(WINDOW)
        or declared["identities"]["BOKE"] != identity
    ):
        raise ValueError("Bökesjön claim protocol scope differs")
    packet = json.loads(
        sample_contributions._pinned_bytes(repository / source, size, digest)
    )
    rows = [
        row for row in packet["rows"] if row["site"]["dataset"]["datasetid"] == dataset
    ]
    if len(rows) != 1:
        raise ValueError("Unique Bökesjön dataset required")
    return {"rows": rows}, {
        **identity,
        "point_age_window_cal_bp_half_open": list(WINDOW),
        "source": {"path": source.as_posix(), "size": size, "sha256": digest},
        "selection_protocol": {
            "path": protocol.as_posix(),
            "sha256": sample_contributions.PROTOCOL_SHA256,
        },
        "taxon_ids": dict(zip(TAXA, TAXON_IDS, strict=True)),
    }


def _reassess(account: dict[str, Any], baseline: dict[str, Any]) -> dict[str, Any]:
    rows = _count_rows(account)
    selected = account["selected_sample_ids"]
    unresolved = account["unassignable_age_sample_ids"]
    same_window = account["window"] == list(WINDOW)
    complete = same_window and bool(selected) and not unresolved
    if complete:
        sample_contributions.summarize_contributions(account)
    agrees = (
        complete
        and selected == list(OWNERS)
        and account["source_sample_count"] == baseline["source_sample_count"]
        and _same_typed(account["age_accounting"], baseline["age_accounting"])
        and _same_typed(rows, _count_rows(baseline))
        and sum(r["grains"] for r in rows) == REPORTED_TOTAL
    )
    original_witnesses = {
        row["sample_id"]
        for row in _count_rows(baseline)
        if 2 * row["counts"]["Betula"] > row["grains"]
    }
    witnesses = [
        r["sample_id"] for r in rows if 2 * r["counts"]["Betula"] > r["grains"]
    ]
    if not same_window:
        full = "incomparable_window"
        witness_status = "incomparable_window"
    else:
        full = "rechecked" if agrees else "needs_reassessment"
        if not witnesses:
            witness_status = "no_remaining_support"
        else:
            witness_status = (
                "supported" if set(witnesses) == original_witnesses else "weakened"
            )
    return {
        "window_cal_bp_half_open": account["window"],
        "original_count": full,
        "selection_status": (
            "some_eligibility_unresolved"
            if unresolved
            else "assessed_nonempty"
            if selected
            else "assessed_empty"
        ),
        "selected_sample_ids": selected,
        "unresolved_sample_ids": unresolved,
        "eligible_sample_rows": rows,
        "named_subset_grains": sum(r["grains"] for r in rows) if rows else None,
        "birch_majority_in_at_least_one_eligible_sample": {
            "status": witness_status,
            "supporting_sample_ids": witnesses,
        },
    }


def _drop_assignments(
    raw: dict[str, Any], sample_ids: tuple[int, ...]
) -> dict[str, Any]:
    changed = deepcopy(raw)
    collection = changed["rows"][0]["site"]["collectionunit"]
    _, _, _, _, _, chronology = sample_contributions.SOURCES["BOKE"]
    samples = collection["dataset"]["samples"]
    removed = set()
    for sample in samples:
        if sample["sampleid"] in sample_ids:
            keep = [age for age in sample["ages"] if age["chronologyid"] != chronology]
            if len(sample["ages"]) - len(keep) == 1:
                removed.add(sample["sampleid"])
            sample["ages"] = keep
    if removed != set(sample_ids):
        raise ValueError("Bökesjön withdrawal target was not uniquely assigned")
    return changed


def _drop_shared_chronology(raw: dict[str, Any]) -> dict[str, Any]:
    changed = deepcopy(raw)
    collection = changed["rows"][0]["site"]["collectionunit"]
    _, _, _, _, _, chronology = sample_contributions.SOURCES["BOKE"]
    catalog = collection["chronologies"]
    collection["chronologies"] = [
        row for row in catalog if row["chronology"]["chronologyid"] != chronology
    ]
    if len(catalog) - len(collection["chronologies"]) != 1:
        raise ValueError("Bökesjön shared chronology was not unique")
    try:
        _audit(changed, WINDOW)
    except ValueError as error:
        if (
            str(error)
            != "Selected chronology model is missing, ambiguous or has a different age basis"
        ):
            raise
    else:
        raise ValueError("Bökesjön audit admitted a withdrawn chronology model")
    return {
        "window_cal_bp_half_open": list(WINDOW),
        "original_count": "chronology_unavailable",
        "selection_status": "chronology_unavailable",
        "selected_sample_ids": None,
        "unresolved_sample_ids": None,
        "eligible_sample_rows": None,
        "named_subset_grains": None,
        "birch_majority_in_at_least_one_eligible_sample": {
            "status": "chronology_unavailable",
            "supporting_sample_ids": None,
        },
    }


def _upper_endpoint_control(raw: dict[str, Any]) -> dict[str, Any]:
    changed = deepcopy(raw)
    collection = changed["rows"][0]["site"]["collectionunit"]
    _, _, _, _, _, chronology = sample_contributions.SOURCES["BOKE"]
    for sample in collection["dataset"]["samples"]:
        for age in sample["ages"]:
            if age["chronologyid"] == chronology:
                age["age"] = WINDOW[1]
    return _audit(changed, WINDOW)


def review_withdrawals(repository: Path) -> dict[str, Any]:
    """Read the pinned original population and run the native reader on each control."""
    raw, scope = _read_source(repository)
    baseline = _audit(raw, WINDOW)
    rows = _count_rows(baseline)
    current = _reassess(baseline, baseline)
    if (
        current["original_count"] != "rechecked"
        or any(2 * row["counts"]["Betula"] <= row["grains"] for row in rows)
        or baseline["source_sample_count"] != 52
    ):
        raise ValueError(
            "Bökesjön calculation does not reproduce the published population"
        )
    # Context is presented with the original claim but never passed to the source selectors.
    context = {"krageholm": "The source protocol lists Krageholm as a comparison site."}
    without_context = _reassess(_audit(raw, WINDOW), baseline)
    return {
        "scope": scope,
        "historical_result": {
            "publication": "README.md#per-sample-contributions-to-the-pooled-window",
            "sample_ids": list(OWNERS),
            "rows": rows,
            "taxon_counts": {
                name: sum(row["counts"][name] for row in rows) for name in TAXA
            },
            "grains": REPORTED_TOTAL,
        },
        "current": current,
        "context": context,
        "controls": {
            "krageholm_context_withdrawn": {"context": {}, **without_context},
            "selected_assignment_withdrawn": _reassess(
                _audit(_drop_assignments(raw, OWNERS[:1]), WINDOW), baseline
            ),
            "outside_assignment_withdrawn": _reassess(
                _audit(_drop_assignments(raw, (552418,)), WINDOW), baseline
            ),
            "two_assignments_withdrawn": _reassess(
                _audit(_drop_assignments(raw, OWNERS[:2]), WINDOW), baseline
            ),
            "all_selected_assignments_withdrawn": _reassess(
                _audit(_drop_assignments(raw, OWNERS), WINDOW), baseline
            ),
            "shared_chronology_withdrawn": _drop_shared_chronology(raw),
            "window_changed": _reassess(_audit(raw, (2699, WINDOW[1])), baseline),
            "valid_model_empty_selection": _reassess(
                _upper_endpoint_control(raw), baseline
            ),
        },
    }
