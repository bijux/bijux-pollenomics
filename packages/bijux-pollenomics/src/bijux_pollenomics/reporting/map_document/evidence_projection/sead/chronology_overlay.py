"""Apply owner-produced historical chronology corrections to copied Atlas claims."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from .models import ClaimIndex


@dataclass(frozen=True)
class HistoricalChronologyRequest:
    """Select a pinned lineage and an explicit historical transition policy.

    Source-bound relative transitions require the owner to recompute every
    corrected claim from the governed acquisition using the historical calendar
    policy. This does not establish permission to redistribute source fields or
    qualify a release.
    """

    country_authority_root: Path
    lineage_sha256: str
    allow_marked_relative_source: bool = False
    allow_source_bound_relative: bool = False

    def __post_init__(self) -> None:
        if (
            type(self.allow_marked_relative_source) is not bool
            or type(self.allow_source_bound_relative) is not bool
            or (self.allow_marked_relative_source and self.allow_source_bound_relative)
            or not self.country_authority_root.is_absolute()
            or len(self.lineage_sha256) != 64
            or any(c not in "0123456789abcdef" for c in self.lineage_sha256)
        ):
            raise ValueError("SEAD historical chronology request differs")


def _canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    except (ValueError, TypeError) as error:
        raise ValueError("SEAD derived chronology JSON differs") from error


def apply_overlay(
    claims: ClaimIndex,
    overlay: Mapping[str, object],
    *,
    allow_marked_relative_source: bool = False,
) -> ClaimIndex:
    """Validate an owner result and copy only its permitted derived fields."""
    if type(allow_marked_relative_source) is not bool:
        raise ValueError("SEAD marked relative source option differs")
    schema = overlay.get("schema_version")
    if (
        allow_marked_relative_source
        and schema != "sead-historical-derived-chronology-overlay.v2"
    ) or (
        not allow_marked_relative_source
        and schema not in (None, "sead-historical-derived-chronology-overlay.v1")
    ):
        raise ValueError("SEAD derived chronology schema differs")
    original: dict[str, Mapping[str, object]] = {}
    for row in claims.rows:
        claim_id = row.get("chronology_claim_id")
        if not isinstance(claim_id, str) or not claim_id or claim_id in original:
            raise ValueError("SEAD derived chronology claim identity differs")
        original[claim_id] = row
    if (
        type(overlay.get("claim_count")) is not int
        or overlay.get("claim_count") != len(original)
        or overlay.get("claim_id_set_sha256")
        != hashlib.sha256(_canonical(sorted(original))).hexdigest()
    ):
        raise ValueError("SEAD derived chronology claim set differs")
    raw = overlay.get("changes")
    if (
        not isinstance(raw, list)
        or type(overlay.get("changed_claim_count")) is not int
        or overlay.get("changed_claim_count") != len(raw)
    ):
        raise ValueError("SEAD derived chronology change count differs")
    changes: dict[str, Mapping[str, object]] = {}
    for change in raw:
        base_fields = {
            "chronology_claim_id",
            "time_start_bp",
            "time_end_bp",
            "original_interval_orientation",
        }
        if not isinstance(change, dict) or (
            set(change) != base_fields
            and not (
                allow_marked_relative_source is True
                and set(change) == base_fields | {"interval_source"}
            )
        ):
            raise ValueError("SEAD derived chronology fields differ")
        claim_id = change.get("chronology_claim_id")
        if (
            not isinstance(claim_id, str)
            or claim_id not in original
            or claim_id in changes
            or not isinstance(change.get("original_interval_orientation"), str)
        ):
            raise ValueError("SEAD derived chronology change identity differs")
        _canonical(change)
        changes[claim_id] = change
    if allow_marked_relative_source:
        from bijux_pollenomics.collection.sources.sead.evidence.chronology_overlay import (
            is_witnessed_marked_relative,
        )

        for claim_id, row in original.items():
            if is_witnessed_marked_relative(row) and (
                claim_id not in changes or "interval_source" not in changes[claim_id]
            ):
                raise ValueError("SEAD marked relative source change missing")
    result: list[Mapping[str, object]] = []
    grouped: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for row in claims.rows:
        claim_id = row["chronology_claim_id"]
        if not isinstance(claim_id, str):
            raise ValueError("SEAD derived chronology claim identity differs")
        change = changes.get(claim_id)
        revised = dict(row)
        if change is not None:
            age = row.get("source_age_value")
            if (
                not isinstance(age, dict)
                or "time_start_bp" not in age
                or "time_end_bp" not in age
            ):
                raise ValueError("SEAD derived chronology source age differs")
            revised["source_age_value"] = {
                **age,
                "time_start_bp": change["time_start_bp"],
                "time_end_bp": change["time_end_bp"],
            }
            revised["original_interval_orientation"] = change[
                "original_interval_orientation"
            ]
            if "interval_source" in change:
                from bijux_pollenomics.collection.sources.sead.evidence.chronology_overlay import (
                    validate_marked_relative_transition,
                )

                revised["source_age_value"] = {
                    **age,
                    "time_start_bp": change["time_start_bp"],
                    "time_end_bp": change["time_end_bp"],
                    "interval_source": change["interval_source"],
                }
                validate_marked_relative_transition(row, revised)
        site = revised.get("source_site_id")
        if not isinstance(site, str) or not site:
            raise ValueError("SEAD derived chronology site differs")
        grouped[site].append(revised)
        result.append(revised)
    return ClaimIndex(
        rows=result, by_site=grouped, country_counts=claims.country_counts.copy()
    )
