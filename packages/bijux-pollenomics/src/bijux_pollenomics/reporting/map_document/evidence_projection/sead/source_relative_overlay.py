"""Apply the source-bound relative-period overlay to retained atlas claims."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
import hashlib

from bijux_pollenomics.collection.sources.sead.evidence.source_relative_overlay import (
    validate_relative_source,
)

from .chronology_overlay import _canonical
from .models import ClaimIndex


def apply_source_relative_overlay(
    claims: ClaimIndex, overlay: Mapping[str, object]
) -> ClaimIndex:
    """Apply validated interpretations without adding native source fields to the reader."""
    if overlay.get("schema_version") != "sead-historical-derived-chronology-overlay.v3":
        raise ValueError("SEAD source-relative overlay schema differs")
    original: dict[str, Mapping[str, object]] = {}
    for row in claims.rows:
        identifier = row.get("chronology_claim_id")
        if not isinstance(identifier, str) or not identifier or identifier in original:
            raise ValueError("SEAD source-relative claim identity differs")
        original[identifier] = row
    if (
        type(overlay.get("claim_count")) is not int
        or overlay.get("claim_count") != len(original)
        or overlay.get("claim_id_set_sha256")
        != hashlib.sha256(_canonical(sorted(original))).hexdigest()
    ):
        raise ValueError("SEAD source-relative claim set differs")
    raw_changes = overlay.get("changes")
    if (
        not isinstance(raw_changes, list)
        or type(overlay.get("changed_claim_count")) is not int
        or overlay.get("changed_claim_count") != len(raw_changes)
    ):
        raise ValueError("SEAD source-relative change count differs")
    changes: dict[str, Mapping[str, object]] = {}
    for change in raw_changes:
        fields = {
            "chronology_claim_id",
            "source_claim_sha256",
            "time_start_bp",
            "time_end_bp",
            "original_interval_orientation",
        }
        if not isinstance(change, dict) or set(change) not in (
            fields,
            fields | {"source_relative_fields"},
        ):
            raise ValueError("SEAD source-relative fields differ")
        identifier = change.get("chronology_claim_id")
        if (
            not isinstance(identifier, str)
            or identifier not in original
            or identifier in changes
        ):
            raise ValueError("SEAD source-relative change identity differs")
        if (
            change.get("source_claim_sha256")
            != hashlib.sha256(_canonical(original[identifier])).hexdigest()
        ):
            raise ValueError("SEAD source-relative retained claim differs")
        if any(
            type(change[key]) is not int and change[key] is not None
            for key in ("time_start_bp", "time_end_bp")
        ) or not isinstance(change.get("original_interval_orientation"), str):
            raise ValueError("SEAD source-relative interval differs")
        changes[identifier] = change

    result: list[Mapping[str, object]] = []
    grouped: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for identifier, row in original.items():
        change = changes.get(identifier)
        relative = row.get("claim_type") == "relative_period"
        if relative and (change is None or "source_relative_fields" not in change):
            raise ValueError("SEAD source-relative claim change missing")
        if not relative and change is not None and "source_relative_fields" in change:
            raise ValueError("SEAD source-relative claim type differs")
        revised = dict(row)
        if change is not None:
            age = row.get("source_age_value")
            if not isinstance(age, dict) or any(
                key not in age for key in ("time_start_bp", "time_end_bp")
            ):
                raise ValueError("SEAD source-relative age differs")
            revised_age = {
                **age,
                "time_start_bp": change["time_start_bp"],
                "time_end_bp": change["time_end_bp"],
            }
            if relative:
                evidence = change["source_relative_fields"]
                if not isinstance(evidence, dict) or set(evidence) != {
                    "source_age_bounds",
                    "source_age_bounds_status",
                    "normalized_period_label",
                    "interval_source",
                }:
                    raise ValueError("SEAD source-relative evidence fields differ")
                if "source_age_bounds" in age or "source_age_bounds_status" in age:
                    raise ValueError("SEAD source-relative retained schema differs")
                old_source = age.get("interval_source")
                new_source = evidence["interval_source"]
                if old_source != new_source and (old_source, new_source) != (
                    "relative_age_bounds",
                    "unresolved",
                ):
                    raise ValueError("SEAD source-relative transition differs")
                validate_relative_source(
                    {**revised_age, **evidence}, change["original_interval_orientation"]
                )
                revised_age.update(
                    {
                        "normalized_period_label": evidence["normalized_period_label"],
                        "interval_source": evidence["interval_source"],
                    }
                )
            revised["source_age_value"] = revised_age
            revised["original_interval_orientation"] = change[
                "original_interval_orientation"
            ]
        site = revised.get("source_site_id")
        if not isinstance(site, str) or not site:
            raise ValueError("SEAD source-relative site identity differs")
        grouped[site].append(revised)
        result.append(revised)
    return ClaimIndex(
        rows=result, by_site=grouped, country_counts=claims.country_counts.copy()
    )
