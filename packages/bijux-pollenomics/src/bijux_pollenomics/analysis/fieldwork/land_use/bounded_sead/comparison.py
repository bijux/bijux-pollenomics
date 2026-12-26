"""Reconcile grouped source claims and distinguish interior from boundary contact."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import json
import math
from typing import Any

from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
    temporal_row_label,
    temporal_row_uncertainty_notes,
)

_SOURCE_FIELDS = (
    "source_family",
    "source_table",
    "source_record_id",
    "source_native_record_id",
    "site_uuid",
    "source_site_id",
    "country_code",
    "latitude_dd",
    "longitude_dd",
    "subject_type",
    "subject_id",
    "sample_group_id",
    "physical_sample_id",
    "analysis_entity_id",
    "analysis_value_id",
    "dataset_id",
    "claim_type",
    "source_age_type",
    "source_age_unit",
    "calibration_status",
    "source_relation_path",
)


def _canonical(value: object) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _index(rows: Sequence[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    result: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("SEAD claim row is not a mapping")
        identifier = row.get("chronology_claim_id")
        if not isinstance(identifier, str) or not identifier or identifier in result:
            raise ValueError("SEAD claim identity is missing or duplicated")
        result[identifier] = row
    return result


def classify_groups(
    features: Sequence[Mapping[str, Any]],
    retained_rows: Sequence[Mapping[str, Any]],
    bounded_rows: Sequence[Mapping[str, Any]],
) -> dict[str, list[Mapping[str, Any]]]:
    """Classify only exact grouped claim joins; reject mixed or drifting inputs.

    This structural comparison does not authenticate caller-provided inputs.
    """
    old, new = _index(retained_rows), _index(bounded_rows)
    if old.keys() != new.keys():
        raise ValueError("SEAD claim identity sets differ")
    result: dict[str, list[Mapping[str, Any]]] = {"eligible": [], "held": []}
    seen_claims: set[str] = set()
    seen_features: set[str] = set()
    for feature in features:
        if not isinstance(feature, Mapping):
            raise ValueError("SEAD feature is not a mapping")
        geometry = feature.get("geometry")
        p = feature.get("properties")
        if (
            not isinstance(geometry, Mapping)
            or geometry.get("type") != "Point"
            or not isinstance(p, Mapping)
        ):
            raise ValueError("SEAD feature structure differs")
        coords = geometry.get("coordinates")
        sem = p.get("temporal_semantics")
        record_id = p.get("record_id")
        if (
            not isinstance(coords, list)
            or len(coords) < 2
            or not isinstance(sem, Mapping)
            or not isinstance(record_id, str)
            or ":" not in record_id
            or record_id in seen_features
        ):
            raise ValueError("SEAD feature identity differs")
        seen_features.add(record_id)
        ids = sem.get("chronology_claim_ids")
        native = sem.get("source_record_ids")
        if (
            not isinstance(ids, list)
            or not ids
            or any(not isinstance(i, str) or not i for i in ids)
            or len(ids) != len(set(ids))
            or not isinstance(native, list)
            or type(p.get("record_count")) is not int
            or p["record_count"] != len(ids)
        ):
            raise ValueError("SEAD feature claim references differ")
        if seen_claims.intersection(ids):
            raise ValueError("SEAD feature claim is duplicated")
        seen_claims.update(ids)
        try:
            prior = [old[i] for i in ids]
            revised = [new[i] for i in ids]
        except KeyError as exc:
            raise ValueError("SEAD feature claim is missing") from exc
        if (
            any(type(value) is not int or value <= 0 for value in native)
            or native != sorted(native)
            or [str(value) for value in native]
            != [str(row.get("source_native_record_id")) for row in prior]
            or type(sem.get("source_record_count")) is not int
            or sem.get("source_record_count") != len(ids)
        ):
            raise ValueError("SEAD native record identities differ")
        first = prior[0]
        if (
            record_id
            != f"{first.get('source_site_id')}:{first.get('claim_type')}:{first.get('source_native_record_id')}"
        ):
            raise ValueError("SEAD primary feature identity differs")
        if (
            p.get("source_url")
            != f"https://browser.sead.se/site/{first.get('source_site_id')}"
        ):
            raise ValueError("SEAD feature site URL differs from source identity")
        kind = first.get("claim_type")
        site_uuid = first.get("site_uuid")
        if (
            not isinstance(kind, str)
            or not kind
            or not isinstance(site_uuid, str)
            or not site_uuid
            or p.get("site_uuid") != site_uuid
            or sem.get("source_family") != "sead"
            or sem.get("evidence_class") != f"sead_{kind}"
        ):
            raise ValueError("SEAD group kind or site identity differs")
        if any(
            row.get("claim_type") != kind or row.get("site_uuid") != site_uuid
            for row in prior
        ):
            raise ValueError("SEAD group kind or site identity differs")
        statuses = []
        for identifier, before, after in zip(ids, prior, revised, strict=True):
            if any(key not in before or key not in after for key in _SOURCE_FIELDS):
                raise ValueError("SEAD source identity is incomplete")
            if _canonical({k: before[k] for k in _SOURCE_FIELDS}) != _canonical(
                {k: after[k] for k in _SOURCE_FIELDS}
            ):
                raise ValueError("SEAD source identity changed")
            a, b = before.get("source_age_value"), after.get("source_age_value")
            if not isinstance(a, Mapping) or not isinstance(b, Mapping):
                raise ValueError("SEAD source age identity is missing")
            if (
                identifier
                != f"sead:{site_uuid}:{kind}:{before['source_native_record_id']}"
            ):
                raise ValueError("SEAD claim ID encoding differs")
            label = temporal_row_label(kind, a)
            if sem.get("original_labels") != ([label] if label else []) or sem.get(
                "uncertainty_notes"
            ) != temporal_row_uncertainty_notes(a):
                raise ValueError("SEAD grouping metadata differs")
            if _canonical(
                {
                    k: v
                    for k, v in a.items()
                    if k not in {"time_start_bp", "time_end_bp"}
                }
            ) != _canonical(
                {
                    k: v
                    for k, v in b.items()
                    if k not in {"time_start_bp", "time_end_bp"}
                }
            ):
                raise ValueError("SEAD source age identity changed")
            for claim, age in ((before, a), (after, b)):
                if (
                    "time_start_bp" not in age
                    or "time_end_bp" not in age
                    or _canonical([age["time_start_bp"], age["time_end_bp"]])
                    != _canonical([claim.get("younger_bp"), claim.get("older_bp")])
                ):
                    raise ValueError("SEAD derived age bounds disagree")
            if (
                str(before["source_site_id"]) != record_id.split(":", 1)[0]
                or _canonical([before["longitude_dd"], before["latitude_dd"]])
                != _canonical(coords[:2])
                or _canonical([before.get("younger_bp"), before.get("older_bp")])
                != _canonical([p.get("time_start_bp"), p.get("time_end_bp")])
            ):
                raise ValueError("SEAD feature and source claim differ")
            if (
                before.get("chronology_eligibility") != "eligible"
                or before.get("comparability_status") != "comparable"
            ):
                raise ValueError("SEAD legacy feature claim is not eligible")
            reasons = after.get("reason_codes")
            if not isinstance(reasons, list) or any(
                not isinstance(reason, str) for reason in reasons
            ):
                raise ValueError("SEAD bounded reasons are invalid")
            if (
                after.get("chronology_eligibility") == "eligible"
                and after.get("comparability_status") == "comparable"
                and _canonical([after.get("younger_bp"), after.get("older_bp")])
                == _canonical([p.get("time_start_bp"), p.get("time_end_bp")])
            ):
                statuses.append("eligible")
            elif (
                after.get("chronology_eligibility") == "refused"
                and after.get("comparability_status") == "context_only"
                and after.get("younger_bp") is None
                and after.get("older_bp") is None
                and "qualified_one_sided_interval" in reasons
            ):
                statuses.append("held")
            else:
                raise ValueError("SEAD bounded status or interval is unsupported")
        if len(set(statuses)) != 1:
            raise ValueError("SEAD grouped claims have mixed bounded status")
        result[statuses[0]].append(feature)
    return result


def partition_window(start: float, end: float, younger: float, older: float) -> str:
    """Classify closed legacy overlap without assuming source endpoint inclusion."""
    if (
        any(
            isinstance(v, bool)
            or not isinstance(v, (int, float))
            or not math.isfinite(v)
            for v in (start, end, younger, older)
        )
        or start >= end
        or younger > older
    ):
        raise ValueError("Time interval is invalid")
    if younger > end or older < start:
        return "disjoint"
    if older == start or younger == end:
        return "boundary_only"
    return "interior"


def _overlap(
    target: Any, start: int, end: int, items: Sequence[Mapping[str, Any]]
) -> dict[str, int]:
    from .. import _intervals_overlap, _within_radius
    from ..context import overlapping_geojson_context

    return overlapping_geojson_context(
        target=target,
        features=items,
        time_start_bp=start,
        time_end_bp=end,
        within_radius=_within_radius,
        intervals_overlap=_intervals_overlap,
    )


def summarize_rows(
    rows: Sequence[Mapping[str, str]], groups: Mapping[str, list[Mapping[str, Any]]]
) -> list[dict[str, object]]:
    """Compare existing fieldwork counts with bounded and boundary-held groups."""
    from .. import _Target, _within_radius

    if set(groups) != {"eligible", "held"}:
        raise ValueError("SEAD grouped status set differs")
    features = groups["eligible"] + groups["held"]
    result: list[dict[str, object]] = []
    seen: set[tuple[str, str, int, int]] = set()
    for row in rows:
        try:
            name = row["target_name"]
            registry_id = row.get("registry_id", "")
            latitude = float(row["latitude"])
            longitude = float(row["longitude"])
            start = int(row["time_start_bp"])
            end = int(row["time_end_bp"])
            expected_records = int(row["sead_temporal_record_count_20km"])
            expected_sites = int(row["sead_site_count_20km"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Sweden fieldwork row is invalid") from exc
        if (
            not name
            or not isinstance(registry_id, str)
            or registry_id != registry_id.strip()
            or not math.isfinite(latitude)
            or not math.isfinite(longitude)
            or start >= end
            or (
                "svar" if registry_id else "unresolved",
                registry_id or name,
                start,
                end,
            )
            in seen
        ):
            raise ValueError("Sweden fieldwork target/window identity differs")
        seen.add(
            ("svar" if registry_id else "unresolved", registry_id or name, start, end)
        )
        target = _Target(
            requested_name=name,
            registry_name=name,
            latitude=latitude,
            longitude=longitude,
            target_class="",
            lake_decision="",
            decision_reason="",
            coordinate_source="",
        )
        legacy = _overlap(target, start, end, features)
        if legacy != {
            "record_count": expected_records,
            "locality_count": expected_sites,
        }:
            raise ValueError(
                f"Sweden fieldwork legacy SEAD counts differ: {name}/{start}-{end}"
            )
        interior = []
        boundary = []
        for feature in groups["eligible"]:
            p = feature["properties"]
            disposition = partition_window(
                start, end, p["time_start_bp"], p["time_end_bp"]
            )
            if disposition == "interior":
                interior.append(feature)
            elif disposition == "boundary_only":
                boundary.append(feature)
        inside = _overlap(target, start, end, interior)
        edge = _overlap(target, start, end, boundary)
        held = _overlap(target, start, end, groups["held"])
        held_boundary = _overlap(
            target,
            start,
            end,
            [
                feature
                for feature in groups["held"]
                if partition_window(
                    start,
                    end,
                    feature["properties"]["time_start_bp"],
                    feature["properties"]["time_end_bp"],
                )
                == "boundary_only"
            ],
        )
        if (
            inside["record_count"] + edge["record_count"] + held["record_count"]
            != legacy["record_count"]
        ):
            raise ValueError("SEAD legacy overlap partition differs")
        held_spatial = [
            f
            for f in groups["held"]
            if _within_radius(
                target,
                longitude=float(f["geometry"]["coordinates"][0]),
                latitude=float(f["geometry"]["coordinates"][1]),
            )
        ]
        result.append(
            {
                "target_name": name,
                **({"registry_id": registry_id} if "registry_id" in row else {}),
                "time_start_bp": start,
                "time_end_bp": end,
                "time_label": row.get("time_label", ""),
                "legacy_overlap_features": legacy["record_count"],
                "legacy_overlap_sites": legacy["locality_count"],
                "eligible_interior_features": inside["record_count"],
                "eligible_interior_sites": inside["locality_count"],
                "eligible_boundary_only_features": edge["record_count"],
                "eligible_boundary_only_sites": edge["locality_count"],
                "held_legacy_anchor_features": held["record_count"],
                "held_legacy_anchor_sites": held["locality_count"],
                "held_legacy_anchor_boundary_features": held_boundary["record_count"],
                "held_legacy_anchor_boundary_sites": held_boundary["locality_count"],
                "held_spatial_features": len(held_spatial),
                "held_spatial_sites": len(
                    {
                        str(feature["properties"].get("source_url", ""))
                        for feature in held_spatial
                    }
                ),
            }
        )
    return result
