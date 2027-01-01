"""Canonical Python admission for map-feature BP chronology."""

from __future__ import annotations

from collections.abc import Mapping
import math

from ...adna.domain.locality import (
    mapping_sample_chronologies,
    mapping_sample_intervals,
)
from ...core.calendar_support import SIGNED_CALENDAR_PROFILE, SignedCalendarSupport
from .adna_exports import (
    LOCALITY_SCHEMA,
    NUMERIC_POSTURES,
    exported_record_semantics,
    is_public_chronology_export,
    validate_locality_export_identity,
    validate_public_geojson_schemas,
)


def _aadr_claim_intervals(
    feature: Mapping[str, object], semantics: object
) -> tuple[tuple[float, float], ...]:
    """Admit only the AADR sample's declared components within its display envelope."""
    raw = feature.get("aadr_date_claim_components")
    owner = feature.get("record_id")
    if (
        not isinstance(semantics, Mapping)
        or semantics.get("source_family") != "aadr"
        or semantics.get("precision_posture") != "sample_coverage_envelope"
        or not isinstance(owner, str)
        or not owner.strip()
        or not isinstance(raw, (list, tuple))
        or len(raw) < 2
        or any(feature.get(key) is not None for key in ("time_year_bp", "time_mean_bp"))
    ):
        return ()
    intervals: list[tuple[float, float]] = []
    for claim in raw:
        if not isinstance(claim, Mapping):
            return ()
        younger, older = claim.get("younger_bp"), claim.get("older_bp")
        datasets = claim.get("datasets")
        if (
            type(younger) is not int
            or type(older) is not int
            or not 0 <= younger <= older <= 2**53 - 1
            or not isinstance(datasets, (list, tuple))
            or not datasets
            or any(not isinstance(name, str) or not name.strip() for name in datasets)
        ):
            return ()
        intervals.append((float(younger), float(older)))
    if finite_number(feature.get("time_start_bp")) != min(
        young for young, _ in intervals
    ) or finite_number(feature.get("time_end_bp")) != max(old for _, old in intervals):
        return ()
    return tuple(intervals)


def _locality_occurrence_intervals(
    feature: Mapping[str, object],
) -> tuple[tuple[float, float], ...]:
    """Keep AADR claim components distinct without changing sample-count consumers."""
    supports = mapping_sample_chronologies(feature)
    ordinary = tuple(
        (interval.younger_bp, interval.older_bp)
        for support, interval in mapping_sample_intervals(feature)
        if not support.source_date_claims
    )
    claimed_supports = [support for support in supports if support.source_date_claims]
    if claimed_supports and str(feature.get("source_family", "")).casefold() != "aadr":
        raise ValueError("Date claim components require their AADR source owner")
    claimed = [
        support
        for support in claimed_supports
        if (
            support.chronology.precision_posture == "sample_coverage_envelope"
            or support.chronology.as_temporal_semantics(source_family="AADR")[
                "comparability_posture"
            ]
            in {"numeric_interval", "numeric_interval_with_caveat"}
        )
    ]
    return ordinary + tuple(
        (claim.younger_bp, claim.older_bp)
        for support in claimed
        for claim in support.source_date_claims
    )


def feature_temporal_admission(
    feature: Mapping[str, object],
    *,
    temporal_profile: str | None = None,
) -> tuple[str, tuple[float, float] | None]:
    """Classify numeric, contextual, refused, and absent feature chronology."""
    calendar_profile_metadata(temporal_profile)
    if temporal_profile is not None:
        try:
            return ("admitted", signed_feature_interval(feature))
        except ValueError:
            return ("refused", None)
    if "source_calendar_support" in feature or "declared_calendar_support" in feature:
        return ("refused", None)
    if feature.get("type") == "FeatureCollection":
        return ("refused", None)
    if feature.get("type") == "Feature":
        try:
            validate_public_geojson_schemas({}, [feature])
        except ValueError:
            return ("refused", None)
        properties = feature.get("properties")
        return (
            feature_temporal_admission(properties)
            if isinstance(properties, Mapping)
            else ("refused", None)
        )
    if "schema_version" in feature and not isinstance(feature["schema_version"], str):
        return ("refused", None)
    temporal_semantics = feature.get("temporal_semantics")
    posture = ""
    refusal_reason = ""
    if isinstance(temporal_semantics, Mapping):
        if any(
            key in temporal_semantics and not isinstance(temporal_semantics[key], str)
            for key in (
                "schema_version",
                "comparability_posture",
                "refusal_reason_code",
            )
        ):
            return ("refused", None)
        if (
            "schema_version" in temporal_semantics
            and temporal_semantics["schema_version"] != "temporal-semantics.v1"
        ):
            return ("refused", None)
        posture = str(temporal_semantics.get("comparability_posture", "")).strip()
        refusal_reason = str(temporal_semantics.get("refusal_reason_code", "")).strip()
    if "temporal_semantics" in feature and not isinstance(temporal_semantics, Mapping):
        return ("refused", None)
    if posture == "refused" or refusal_reason:
        return ("refused", None)
    if "aadr_date_claim_components" in feature:
        components = _aadr_claim_intervals(feature, temporal_semantics)
        if not components:
            return ("refused", None)
        return (
            "admitted",
            (min(young for young, _ in components), max(old for _, old in components)),
        )
    exported_semantics = exported_record_semantics(feature)
    owned_locality = (
        "sample_chronologies" in feature
        and feature.get("chronology_role") == "locality_sample_coverage_hull"
        and exported_semantics is None
    )
    # JSON numbers above the safe integer boundary cannot retain source identity in browsers.
    if (
        isinstance(temporal_semantics, Mapping)
        and temporal_semantics.get("evidence_class") == "pollen_site_sequence_coverage"
        and not is_public_chronology_export(feature)
        and "sample_chronology" not in feature
        and "sample_chronologies" not in feature
        and any(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and value > 2**53 - 1
            for value in (
                feature.get("time_start_bp"),
                feature.get("time_end_bp"),
                feature.get("time_mean_bp"),
                feature.get("time_year_bp"),
                temporal_semantics.get("time_start_bp"),
                temporal_semantics.get("time_end_bp"),
            )
        )
    ):
        return ("refused", None)
    if "sample_chronologies" in feature and (
        feature.get("chronology_role") != "locality_sample_coverage_hull"
    ):
        return ("refused", None)
    # Contextual hull metadata cannot replace owned sample occurrences;
    # explicit feature-level refusals remain authoritative above.
    if (
        not owned_locality
        and not (
            isinstance(temporal_semantics, Mapping)
            and temporal_semantics.get("evidence_class")
            == "pollen_site_sequence_coverage"
        )
        and "temporal_semantics" in feature
        and posture not in NUMERIC_POSTURES
    ):
        return ("contextual", None)
    if exported_semantics is not None:
        if (
            exported_semantics.get("refusal_reason_code")
            or exported_semantics.get("comparability_posture") == "refused"
        ):
            return ("refused", None)
        if (
            "temporal_semantics" in feature and posture not in NUMERIC_POSTURES
        ) or exported_semantics.get("comparability_posture") not in NUMERIC_POSTURES:
            return ("contextual", None)
        start = finite_number(exported_semantics.get("time_start_bp"))
        end = finite_number(exported_semantics.get("time_end_bp"))
        return (
            ("admitted", (start, end))
            if start is not None and end is not None and start <= end
            else ("refused", None)
        )
    if feature.get("schema_version") == LOCALITY_SCHEMA and (
        "sample_chronologies" not in feature or "localities" in feature
    ):
        return ("refused", None)
    if feature.get("schema_version") == LOCALITY_SCHEMA:
        try:
            validate_locality_export_identity(feature)
        except ValueError:
            return ("refused", None)
    if "sample_chronology" in feature:
        return ("refused", None)
    if "sample_chronologies" in feature:
        if feature.get("chronology_role") != "locality_sample_coverage_hull":
            return ("refused", None)
        try:
            supports = mapping_sample_chronologies(feature)
        except (TypeError, ValueError):
            return ("refused", None)
        identifiers = feature.get("sample_ids", feature.get("sample_record_ids", []))
        if not isinstance(identifiers, (list, tuple)) or len(supports) != len(
            identifiers
        ):
            return ("refused", None)
        try:
            intervals = _locality_occurrence_intervals(feature)
        except (TypeError, ValueError):
            return ("refused", None)
        if not intervals:
            return ("contextual", None)
        return (
            "admitted",
            (min(pair[0] for pair in intervals), max(pair[1] for pair in intervals)),
        )
    if not _declared_temporal_interval_matches(
        temporal_semantics,
        feature.get("time_start_bp"),
        feature.get("time_end_bp"),
    ):
        return ("refused", None)
    interval: tuple[float, float] | None = None
    declaration_status = "absent"
    if "time_start_bp" in feature or "time_end_bp" in feature:
        raw_start = feature.get("time_start_bp")
        raw_end = feature.get("time_end_bp")
        if raw_start is not None or raw_end is not None:
            declaration_status = "refused"
            start = finite_number(raw_start)
            end = finite_number(raw_end)
            if start is not None and end is not None and start <= end:
                interval = (start, end)
                declaration_status = "admitted"
    if declaration_status == "absent":
        for key in ("time_mean_bp", "time_year_bp"):
            if key not in feature or feature.get(key) is None:
                continue
            point = finite_number(feature.get(key))
            if point is None or not _declared_temporal_interval_matches(
                temporal_semantics, None, None, point=point
            ):
                return ("refused", None)
            interval = (point, point)
            declaration_status = "admitted"
            break
    if declaration_status == "refused":
        return ("refused", None)
    if declaration_status == "admitted":
        # A validated sequence coverage hull can contain gaps between windows.
        if isinstance(temporal_semantics, Mapping) and (
            temporal_semantics.get("evidence_class") == "pollen_site_sequence_coverage"
            and not is_public_chronology_export(feature)
            and "sample_chronology" not in feature
            and "sample_chronologies" not in feature
        ):
            return ("contextual", None)
        if posture not in {
            "numeric_interval",
            "numeric_interval_with_caveat",
            "mixed_interval_and_context",
        }:
            return ("contextual", None)
        return ("admitted", interval)
    if isinstance(temporal_semantics, Mapping) and temporal_semantics:
        if posture in {
            "numeric_interval",
            "numeric_interval_with_caveat",
            "mixed_interval_and_context",
        }:
            return ("refused", None)
        return ("contextual", None)
    return ("absent", None)


def feature_interval(
    feature: Mapping[str, object], *, temporal_profile: str | None = None
) -> tuple[float, float] | None:
    """Return admitted display/navigation extent; use components for selection."""
    status, interval = feature_temporal_admission(
        feature, temporal_profile=temporal_profile
    )
    return interval if status == "admitted" else None


def finite_number(value: object) -> float | None:
    """Read a canonical numeric scalar without source-text or boolean coercion."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    if isinstance(value, int) and number != value:
        return None
    return number if math.isfinite(number) and number >= 0 else None


def _declared_temporal_interval_matches(
    semantics: object, start: object, end: object, *, point: object = None
) -> bool:
    """Check declared bounds against a duplicate interval or an effective fallback point."""
    if not isinstance(semantics, Mapping):
        return True
    raw_start = semantics.get("time_start_bp")
    raw_end = semantics.get("time_end_bp")
    if raw_start is None and raw_end is None:
        return True
    declared_start = finite_number(raw_start)
    declared_end = finite_number(raw_end)
    if declared_start is None or declared_end is None or declared_start > declared_end:
        return False
    if start is None and end is None:
        if point is None:
            return True
        number = finite_number(point)
        return number is not None and declared_start <= number <= declared_end
    return declared_start == finite_number(start) and declared_end == finite_number(end)


def calendar_profile_metadata(profile: str | None) -> dict[str, str]:
    """Validate explicit caller authorization; never infer it from numeric signs."""
    if profile is None:
        return {}
    if not isinstance(profile, str) or profile != SIGNED_CALENDAR_PROFILE:
        raise ValueError("Unsupported map calendar profile")
    return {"temporal_profile": profile, "temporal_axis": "BP1950"}


def read_calendar_profile(payload: Mapping[str, object]) -> str | None:
    """Read the exact optional envelope discriminator without enabling a legacy call."""
    if "temporal_profile" not in payload and "temporal_axis" not in payload:
        return None
    if (
        payload.get("temporal_profile") != SIGNED_CALENDAR_PROFILE
        or payload.get("temporal_axis") != "BP1950"
    ):
        raise ValueError("Map calendar profile and axis disagree")
    return SIGNED_CALENDAR_PROFILE


def signed_support_pair(
    value: Mapping[str, object],
) -> tuple[SignedCalendarSupport, SignedCalendarSupport]:
    """Admit only closed source support inside its declared stationary envelope."""
    source = SignedCalendarSupport.from_dict(value.get("source_calendar_support"))
    declared = SignedCalendarSupport.from_dict(value.get("declared_calendar_support"))
    if (
        source.support_kind != "closed_age_support"
        or declared.support_kind != "declared_stationarity_envelope"
    ):
        raise ValueError("Signed map requires closed age and stationarity supports")
    if not declared.contains(source.younger_bp) or not declared.contains(
        source.older_bp
    ):
        raise ValueError("Signed source support is outside its declared envelope")
    return source, declared


def support_matches(support: SignedCalendarSupport, raw: object) -> bool:
    """Join strict browser-domain numbers by value, retaining source bytes separately."""
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        return False
    try:
        candidate = SignedCalendarSupport(
            raw[0], raw[1], support_kind=support.support_kind
        )
    except ValueError:
        return False
    return candidate == support


def signed_feature_interval(feature: Mapping[str, object]) -> tuple[float, float]:
    """Read a typed synthetic anchor after its caller validates the complete view."""
    if "temporal_semantics" in feature:
        raise ValueError("Signed feature cannot mix legacy temporal semantics")
    source, declared = signed_support_pair(feature)
    raw_source = feature.get("source_age_support_bp")
    if (
        feature.get("data_kind") != "synthetic"
        or feature.get("evidence_role") != "model_output"
        or feature.get("scientific_acceptance") != "not_evaluated"
        or feature.get("age_type") != "calendar_bp"
        or not isinstance(raw_source, list)
        or len(raw_source) != 1
        or not support_matches(source, raw_source[0])
        or not support_matches(
            declared, (feature.get("time_start_bp"), feature.get("time_end_bp"))
        )
    ):
        raise ValueError("Signed map feature metadata contradicts its support")
    return declared.younger_bp, declared.older_bp


__all__ = [
    "calendar_profile_metadata",
    "read_calendar_profile",
    "signed_support_pair",
    "support_matches",
    "feature_interval",
    "feature_temporal_admission",
    "finite_number",
]


def feature_occurrence_intervals(
    feature: Mapping[str, object], *, temporal_profile: str | None = None
) -> tuple[tuple[float, float], ...]:
    """Return disjoint source-owned supports for temporal selection/indexing.

    The existing single-interval function provides navigation/display extent only
    when a feature owns multiple sample supports.
    """
    status, interval = feature_temporal_admission(
        feature, temporal_profile=temporal_profile
    )
    if status != "admitted":
        return ()
    if feature.get("type") == "Feature":
        properties = feature.get("properties")
        return (
            feature_occurrence_intervals(properties)
            if isinstance(properties, Mapping)
            else ()
        )
    if temporal_profile is None and "aadr_date_claim_components" in feature:
        return _aadr_claim_intervals(feature, feature.get("temporal_semantics"))
    if temporal_profile is None and "sample_chronologies" in feature:
        if feature.get("chronology_role") != "locality_sample_coverage_hull":
            return ()
        try:
            return _locality_occurrence_intervals(feature)
        except (TypeError, ValueError):
            return ()
    return () if interval is None else (interval,)
