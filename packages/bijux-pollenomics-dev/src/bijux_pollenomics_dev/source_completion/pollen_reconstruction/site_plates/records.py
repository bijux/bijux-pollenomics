"""Bind plate rows to admitted native owners without selecting scientific models."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import re
from typing import Any

from ...swedish_source_use.neotoma_json import native_json_text

OWNERS = ("site_id", "collection_unit_id", "dataset_id", "sample_id")
FIELDS = (
    "figure_row_id",
    "role",
    *OWNERS,
    "observation_id",
    "variable_id",
    "source_reported_name",
    "source_unit",
    "depth",
    "depth_unit",
    "value",
    "status",
    "source_status",
    "reason",
    "source_locator",
    "chronology_id",
    "chronology_claim_id",
    "native_age_ordinal",
    "source_age_json",
    "scientific_admission",
    "scale",
)


@dataclass(frozen=True)
class PlateRecords:
    """An early observation plate, never a fully measured reconstruction."""

    site_id: str
    name: str
    rows: tuple[dict[str, Any], ...]
    sample_count: int


def _number(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("Plate numeric values require an exact finite number")
    try:
        number = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError("Plate numeric value is invalid") from error
    if not number.is_finite():
        raise ValueError("Plate numeric values must be finite")
    return str(value)


def _row(role: str, identity: dict[str, Any], **values: Any) -> dict[str, Any]:
    key = native_json_text({"role": role, **identity})
    return {
        **dict.fromkeys(FIELDS),
        **identity,
        **values,
        "role": role,
        "figure_row_id": "row-" + sha256(key.encode()).hexdigest(),
    }


def _age_unavailable(dataset: dict[str, Any]) -> tuple[str, str]:
    status = dataset.get("chronology_source_status")
    if status == "refused":
        reason = dataset.get("chronology_source_reason")
        if reason is not None and not isinstance(reason, str):
            raise ValueError("A chronology refusal reason must be text or unavailable")
        return "source_age_use_refused", reason or "Chronology use is refused"
    if status == "permitted":
        return (
            "source_age_unreported_in_assessed_projection",
            "Chronology use is permitted, but this projection has no age value; no age inferred",
        )
    return (
        "source_age_authority_unavailable",
        "Chronology source authority is unavailable",
    )


def plate_records(
    dossier: dict[str, Any],
    observations: list[dict[str, Any]],
    samples: list[dict[str, Any]],
) -> PlateRecords:
    """Preserve permitted observations and explicit unavailable panel roles.

    The caller supplies the freshly guarded observed-profile transaction. This
    presentation function neither grants a source use nor recovers denied data.
    """
    site = dossier["site_id"]
    native = dossier["native_site_id"]
    if type(native) is not int or native <= 0 or site != f"neotoma:site:{native}":
        raise ValueError("Plate site identity is not canonical")
    index = {row["sample_id"]: row for row in samples}
    if (
        type(dossier["registered_samples"]) is not int
        or dossier["registered_samples"] < 0
        or len(index) != len(samples)
        or len(index) != dossier["registered_samples"]
    ):
        raise ValueError("Plate sample roster differs from the site dossier")
    datasets = {
        row["dataset_id"]: row["collection_unit_id"]
        for row in dossier["dataset_timeline"]
    }
    timeline = {row["dataset_id"]: row for row in dossier["dataset_timeline"]}
    if len(timeline) != len(dossier["dataset_timeline"]):
        raise ValueError("A plate dataset owner is repeated")
    for row in samples:
        for field, kind in zip(
            OWNERS, ("site", "collection-unit", "dataset", "sample"), strict=True
        ):
            if (
                not isinstance(row[field], str)
                or re.fullmatch(rf"neotoma:{kind}:[1-9][0-9]*", row[field]) is None
            ):
                raise ValueError("Plate native owner identity is invalid")
        if (
            row["site_id"] != site
            or datasets.get(row["dataset_id"]) != row["collection_unit_id"]
        ):
            raise ValueError("Plate sample has a foreign native owner")
    rows: list[dict[str, Any]] = []
    observed_samples: set[str] = set()
    for occurrence in observations:
        sample = index.get(occurrence["sample_id"])
        if sample is None or any(occurrence[k] != sample[k] for k in OWNERS):
            raise ValueError("Plate observation has a foreign native owner")
        if sample["source_use_status"] != "permitted":
            # The authorized sample roster can retain one refusal; the count
            # grant must not leak observation identity, channel or multiplicity.
            continue
        observed_samples.add(sample["sample_id"])
        identity = {
            **{k: sample[k] for k in OWNERS},
            "observation_id": occurrence.get("observation_id"),
            "variable_id": occurrence["variable_id"],
        }
        if occurrence["source_use_status"] != "permitted":
            raise ValueError("Plate observation contradicts its sample permission")
        status = occurrence["observation_status"]
        value = (
            _number(occurrence.get("exact_numeric_value"))
            if status in {"reported_zero", "reported_positive"}
            else None
        )
        if value is not None and (
            Decimal(value) < 0 or (Decimal(value) == 0) != (status == "reported_zero")
        ):
            raise ValueError("Plate value contradicts its reported status")
        if status in {"reported_zero", "reported_positive"} and value is None:
            raise ValueError("Reported plate value is missing")
        depth = _number(sample.get("depth"))
        if _number(occurrence.get("depth")) != depth:
            raise ValueError("Plate observation depth differs from its sample")
        rows.append(
            _row(
                "observed",
                identity,
                value=value,
                depth=depth,
                depth_unit=sample.get("depth_unit"),
                source_reported_name=occurrence.get("source_reported_name"),
                source_unit=occurrence.get("source_unit"),
                status=status,
                reason=occurrence.get("depth_status")
                if depth is None
                else "Literal source channel; missing is not zero",
                source_locator=occurrence.get("native_source_locator")
                or occurrence.get("source_locator"),
                scientific_admission="literal_channel_not_approved_ecological_class",
                scale="source_observation",
            )
        )
    for sample in samples:
        if sample["sample_id"] in observed_samples:
            continue
        permitted = sample["source_use_status"] == "permitted"
        rows.append(
            _row(
                "observed",
                {k: sample[k] for k in OWNERS},
                status="unreported_no_observation_rows"
                if permitted
                else "source_use_refused",
                depth=_number(sample.get("depth")) if permitted else None,
                depth_unit=sample.get("depth_unit") if permitted else None,
                reason="Sample retained without observation rows; unavailable is not zero",
                scientific_admission="not_assessed",
                scale="source_observation",
            )
        )
    if not samples:
        rows.append(
            _row(
                "observed",
                {"site_id": site},
                status="unavailable_no_observation_rows",
                reason="No permitted observation rows; unavailable is not a measured zero",
                scientific_admission="not_assessed",
                scale="source_observation",
            )
        )
    aged_samples: set[str] = set()
    for claim in dossier["source_age_claims"]:
        sample = index.get(claim["sample_id"])
        if sample is None or any(claim[k] != sample[k] for k in OWNERS):
            raise ValueError("Plate age claim has a foreign native owner")
        if (
            timeline[sample["dataset_id"]].get("chronology_source_status")
            != "permitted"
        ):
            # A chronology denial also withholds its model/occurrence identities.
            continue
        aged_samples.add(sample["sample_id"])
        identity = {
            **{k: sample[k] for k in OWNERS},
            "chronology_id": claim.get("chronology_id"),
            "chronology_claim_id": claim.get("chronology_claim_id"),
            "native_age_ordinal": claim.get("native_age_ordinal"),
        }
        ordinal = identity["native_age_ordinal"]
        if ordinal is not None and (type(ordinal) is not int or ordinal < 0):
            raise ValueError(
                "A native source age ordinal must be a nonnegative integer"
            )
        claim_id = identity["chronology_claim_id"]
        unresolved = claim.get("status") == "unresolved_native_chronology_identity"
        if claim_id is None:
            if (
                not unresolved
                or ordinal is None
                or identity["chronology_id"] is not None
            ):
                raise ValueError("A source age occurrence identity is required")
        elif (
            not isinstance(claim_id, str)
            or not claim_id
            or claim_id != claim_id.strip()
        ):
            raise ValueError("A source age occurrence identity is invalid")
        permitted = (
            timeline[sample["dataset_id"]].get("chronology_source_status")
            == "permitted"
            and claim.get("source_age") is not None
        )
        if permitted and not isinstance(claim["source_age"], dict):
            raise ValueError("A permitted source age claim requires a source object")
        missing_status, missing_reason = _age_unavailable(
            timeline[sample["dataset_id"]]
        )
        depth_permitted = sample["source_use_status"] == "permitted"
        rows.append(
            _row(
                "source_age_support",
                identity,
                depth=_number(sample.get("depth")) if depth_permitted else None,
                depth_unit=sample.get("depth_unit") if depth_permitted else None,
                source_age_json=native_json_text(claim["source_age"])
                if permitted
                else None,
                source_unit=claim["source_age"].get("agetype")
                if permitted and isinstance(claim["source_age"].get("agetype"), str)
                else None,
                source_locator=claim.get("source_locator"),
                status="source_chronology_identity_unresolved"
                if permitted and unresolved
                else "source_claim_unreviewed"
                if permitted
                else missing_status,
                reason="Source-owned age support; no approved chronology or calendar mapping"
                if permitted
                else missing_reason,
                scientific_admission="not_selected_or_approved",
                scale="source_age_claim",
            )
        )
    for sample in samples:
        if sample["sample_id"] in aged_samples:
            continue
        status, reason = _age_unavailable(timeline[sample["dataset_id"]])
        depth_permitted = sample["source_use_status"] == "permitted"
        rows.append(
            _row(
                "source_age_support",
                {k: sample[k] for k in OWNERS},
                status=status,
                reason=reason,
                depth=_number(sample.get("depth")) if depth_permitted else None,
                depth_unit=sample.get("depth_unit") if depth_permitted else None,
                scientific_admission="not_selected_or_approved",
                scale="source_age_claim",
            )
        )
    for role, scale in (
        ("approved_age", "approved_age"),
        ("regional", "regional_cover"),
        ("local", "local_cover"),
        ("recent_change", "cover_change"),
    ):
        source_role = "change" if role == "recent_change" else role
        states = [
            r
            for r in dossier.get("planned_products", [])
            if r.get("role") == source_role
        ]
        if len(states) > 1:
            raise ValueError("A source model disposition is repeated")
        state = states[0] if states else {}
        source_status = state.get("status", "not_admitted_to_early_observation_plate")
        if role == "approved_age":
            source_status = (dossier.get("observed_profile") or {}).get(
                "age_panel_status", "not_admitted_to_early_observation_plate"
            )
        reason = state.get(
            "next_action",
            "No admitted owner result is supplied to this early observation plate",
        )
        if not isinstance(source_status, str) or not isinstance(reason, str):
            raise ValueError("Source model disposition fields must be text")
        if source_status not in {
            "pending_analysis",
            "unavailable",
            "refused",
            "source_use_refused",
            "not_attempted",
            "not_run",
            "numerical_refusal",
            "numerical_failure",
            "failed",
            "not_admitted_to_early_observation_plate",
            "unavailable_no_approved_sample_chronology_and_pooling",
        }:
            raise ValueError(
                "A supported scientific panel requires a bound owner product; the early renderer cannot substitute an unavailable panel"
            )
        rows.append(
            _row(
                role,
                {"site_id": site},
                status="unavailable",
                source_status=source_status,
                reason=reason,
                scientific_admission="not_established",
                scale=scale,
            )
        )
    if len({row["figure_row_id"] for row in rows}) != len(rows):
        raise ValueError("Plate row identity is repeated")
    name = dossier.get("name")
    if name is not None and not isinstance(name, str):
        raise ValueError("A source site name must be text or unavailable")
    return PlateRecords(site, name or site, tuple(rows), len(samples))
