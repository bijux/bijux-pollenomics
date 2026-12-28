"""Reconcile KRAG chronology decisions with physical pollen owners."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.calendar_support import SIGNED_CALENDAR_PROFILE

from ....essd_reproduction.nordic_coupled import regional_source_support
from ....essd_reproduction.nordic_coupled.cohorts import krageholm_regional
from .taxa.native import literal_pollen_denominator
from .window_checks import (
    check_marginal_windows,
    check_point_windows,
    marginal_request,
    point_ownership,
    represented_age,
    signed_calendar_point,
)

CALIBRATED_BP = regional_source_support.CHRONOLOGY["selected_native_type"]


def _source_owners(
    document: dict[str, Any], identity: dict[str, int]
) -> list[dict[str, Any]]:
    dataset = identity["dataset_id"]
    sites = [
        row["site"]
        for row in document["rows"]
        if row["site"]["dataset"]["datasetid"] == dataset
    ]
    if len(sites) != 1:
        raise ValueError("KRAG source dataset must be unique")
    site = sites[0]
    unit = site["collectionunit"]
    declared_ids = (
        (site["siteid"], identity["site_id"]),
        (site["dataset"]["datasetid"], dataset),
        (unit["collectionunitid"], identity["collection_unit_id"]),
        (unit["dataset"]["datasetid"], dataset),
    )
    if any(
        type(actual) is not int or actual != expected
        for actual, expected in declared_ids
    ):
        raise ValueError(
            "KRAG source site, collection unit or dataset identity differs"
        )
    chronology = identity["chronology_id"]
    models = [
        row["chronology"]
        for row in unit["chronologies"]
        if row["chronology"]["chronologyid"] == chronology
    ]
    if (
        len(models) != 1
        or type(models[0]["chronologyid"]) is not int
        or models[0]["chronology"]["modelagetype"] != CALIBRATED_BP
        or models[0]["chronology"]["chronologyname"]
        != regional_source_support.CHRONOLOGY["selected_name"]
    ):
        raise ValueError("KRAG source chronology model or age type differs")
    samples: list[dict[str, Any]] = unit["dataset"]["samples"]
    for field in ("sampleid", "analysisunitid"):
        ids = [sample[field] for sample in samples]
        if (
            len(ids) != 96
            or any(type(owner) is not int or owner <= 0 for owner in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError(f"KRAG source {field} roster differs")
    return samples


def _age_decision(
    sample: dict[str, Any], chronology: int
) -> tuple[Fraction | None, Fraction | None, Fraction | None, str]:
    claims = [age for age in sample["ages"] if age.get("chronologyid") == chronology]
    if not claims:
        return None, None, None, "missing_selected_chronology"
    if len(claims) != 1 or type(claims[0]["chronologyid"]) is not int:
        return None, None, None, "ambiguous_selected_chronology"
    age = claims[0]
    if (
        age.get("agetype") != CALIBRATED_BP
        or age.get("chronologyname")
        != regional_source_support.CHRONOLOGY["selected_name"]
    ):
        return None, None, None, "invalid_selected_age_type"
    point = signed_calendar_point(
        age.get("age"), convention=SIGNED_CALENDAR_PROFILE, epoch_ce=1950
    )
    younger = represented_age(age.get("ageyounger"))
    older = represented_age(age.get("ageolder"))
    if point is None:
        return None, younger, older, "invalid_selected_point_age"
    if (age.get("ageyounger") is not None and (younger is None or younger > point)) or (
        age.get("ageolder") is not None and (older is None or older < point)
    ):
        return point, younger, older, "invalid_marginal_bounds"
    reason = "missing_marginal_bounds" if younger is None or older is None else "known"
    return point, younger, older, reason


def _fraction_text(value: Fraction | None) -> str | None:
    return str(value) if value is not None else None


def reconcile_krageholm_model_panel(
    repository: Path,
    document: dict[str, Any],
    owners: list[dict[str, Any]],
    window: tuple[int, int],
) -> dict[str, Any]:
    """Rejoin the maintained conditional regional model panel to physical owners."""
    support_path = repository / regional_source_support.PROTOCOL
    support_raw = support_path.read_bytes()
    support = regional_source_support.project(document, json.loads(support_raw))
    model_protocol, model_pin = krageholm_regional.declaration(repository)
    (cohort,) = [
        row
        for row in krageholm_regional.anchor_windows(support, model_protocol)
        if row["window"] == list(window)
    ]
    samples = support["samples"]
    if [
        (sample["sample_id"], sample["analysisunit_id"], sample["pollen_N"])
        for sample in samples
    ] != [
        (owner["sample_id"], owner["analysis_unit_id"], owner["pollen_N"])
        for owner in owners
    ] or cohort["sample_ids"] != [
        row["sample_id"] for row in owners if row["point_status"] == "selected"
    ]:
        raise ValueError("KRAG model panel and exact source owner ledgers differ")
    included = [sample for sample in samples if sample["window"] == list(window)]
    return {
        "model_protocol": model_pin,
        "source_support_protocol": {
            "path": regional_source_support.PROTOCOL.as_posix(),
            "sha256": hashlib.sha256(support_raw).hexdigest(),
        },
        "members": [
            {
                "sample_id": sample["sample_id"],
                "analysis_unit_id": sample["analysisunit_id"],
                "projected_panel_N": sample["panel_N"],
                "reported_pollen_N": sample["pollen_N"],
                "nonpanel_literal_pollen_N": sample["excluded_pollen_N"],
            }
            for sample in included
        ],
        "axis": list(regional_source_support.TAXA),
        "projected_counts": cohort["panel_counts"],
        "projected_panel_N": cohort["panel_N"],
        "reported_pollen_N": cohort["pollen_N"],
        "nonpanel_literal_pollen_N": cohort["excluded_pollen_N"],
        "scope": "Literal two-taxon source support for the named conditional model only; scientific admission and unique PPE-excluded grains remain unestablished.",
    }


def reconcile_krageholm_chronology(
    document: dict[str, Any],
    identity: dict[str, int],
    window: tuple[int, int],
    *,
    point_checker: Path | None = None,
    marginal_checker: Path | None = None,
) -> dict[str, Any]:
    """Retain the complete roster while checking only admissible age comparisons."""
    requests: list[dict[str, Any]] = []
    decisions: list[tuple[Fraction, str | None]] = []
    rows: list[dict[str, Any]] = []
    boundary_owners: list[int] = []
    lower, upper = window
    if lower >= upper:
        raise ValueError("Invalid KRAG half-open review window")
    for sample in _source_owners(document, identity):
        point, younger, older, reason = _age_decision(sample, identity["chronology_id"])
        usable = point if reason in {"known", "missing_marginal_bounds"} else None
        grid_status, owner = point_ownership(usable)
        if usable is not None:
            decisions.append((usable, owner))
        point_state = (
            "refused"
            if usable is None
            else "selected"
            if lower <= usable < upper
            else "outside"
        )
        marginal_state = "unknown"
        if reason == "known":
            assert younger is not None and older is not None
            overlap = younger < upper and lower <= older
            requests.append(marginal_request(younger, older, window, overlap))
            marginal_state = "overlap" if overlap else "outside"
            if younger in (lower, upper) or older in (lower, upper):
                boundary_owners.append(sample["sampleid"])
        rows.append(
            {
                "sample_id": sample["sampleid"],
                "analysis_unit_id": sample["analysisunitid"],
                "point_age_bp": _fraction_text(point),
                "younger_bound_bp": _fraction_text(younger),
                "older_bound_bp": _fraction_text(older),
                "point_status": point_state,
                "marginal_status": marginal_state,
                "age_evidence": reason,
                "landclim_window_status": grid_status,
                "landclim_window": owner,
                **literal_pollen_denominator(sample["datum"]),
            }
        )
    if (
        marginal_checker is not None
        and requests
        and not all(check_marginal_windows(marginal_checker, requests))
    ):
        raise ValueError("KRAG marginal check refused an owner disposition")
    point_checks = (
        check_point_windows(point_checker, decisions)
        if point_checker is not None
        else 0
    )
    return {
        "identity": identity,
        "age_basis": {
            "profile": SIGNED_CALENDAR_PROFILE,
            "source_age_type": CALIBRATED_BP,
            "epoch_ce": 1950,
            "age_unit": "years",
            "sign_convention": "older ages are positive",
        },
        "point_window": {"bounds_bp": list(window), "endpoints": "closed_open"},
        "marginal_bound_rule": "reported ordered bounds treated as closed for overlap",
        "marginal_boundary_owner_ids": boundary_owners,
        "model_admission": "not_established_by_native_age_and_count_review",
        "continuous_monotonicity": "unverified",
        "exact_checks": {
            "point_owner_window_decisions": point_checks,
            "marginal_owner_decisions": len(requests)
            if marginal_checker is not None
            else 0,
        },
        "owners": rows,
    }
