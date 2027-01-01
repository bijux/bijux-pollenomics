"""Build locality identities and retain sample chronology support."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
import re

from bijux_pollenomics.adna.domain.models import (
    AdnaChronology,
    AdnaCoordinate,
    AdnaLocalityIdentity,
    AdnaLocalitySummary,
    AdnaSampleRecord,
)

from ...core.bp_time import (
    build_bp_interval_label,
    merge_bp_intervals,
    midpoint_bp_year,
)
from ...core.temporal_semantics import (
    BpInterval,
    InvalidBpIntervalError,
    canonical_bp_interval,
)
from ..species.definitions import resolve_species_definition
from .models.localities import AdnaSampleChronologySupport
from .source_text import optional_source_text

__all__ = [
    "build_locality_identity",
    "locality_group_key",
    "locality_sample_intervals",
    "mapping_sample_chronologies",
    "mapping_sample_intervals",
    "summarize_sample_localities",
]


def locality_group_key(locality: AdnaLocalitySummary) -> tuple[str, ...]:
    """Return a tagged namespace/token key or a source-text fallback key.

    Tokenless keys fingerprint the locality name, species and source coordinate text.
    A fingerprint is not anonymization and does not assert source co-location.
    """
    if locality.locality_token:
        return ("token", locality.locality_namespace, locality.locality_token)
    evidence = (
        locality.locality or "unspecified-locality",
        locality.species_latin_name,
        locality.latitude_text or "",
        locality.longitude_text or "",
    )
    encoded = json.dumps(evidence, ensure_ascii=True, separators=(",", ":")).encode()
    return ("fallback", locality.locality_namespace, sha256(encoded).hexdigest())


def _coordinate_identity(value: str) -> tuple[str, ...]:
    """Represent numeric source coordinates exactly without discarding signs."""
    try:
        number = Decimal(value.strip())
    except (InvalidOperation, ValueError):
        return ("source-text", value)
    sign, source_digits, exponent = number.as_tuple()
    if not isinstance(exponent, int):
        return ("source-text", value)
    if not any(source_digits):
        return ("number", "+", "0", "0")
    digits = list(source_digits)
    while digits[-1] == 0:
        digits.pop()
        exponent += 1
    return ("number", "-" if sign else "+", "".join(map(str, digits)), str(exponent))


def build_locality_identity(
    *,
    species_name: str,
    source_family: str,
    locality_text: str,
    political_entity: str,
    latitude_text: str,
    longitude_text: str,
) -> AdnaLocalityIdentity:
    """Build a canonical shared locality anchor for species-aware ancient-DNA records."""
    species = resolve_species_definition(species_name)
    locality_slug = _slugify(locality_text)
    political_slug = _slugify(political_entity)
    source_slug = _slugify(source_family)
    coordinate_fields = {
        "latitude": _coordinate_identity(latitude_text),
        "longitude": _coordinate_identity(longitude_text),
    }
    encoded = json.dumps(
        coordinate_fields, sort_keys=True, separators=(",", ":")
    ).encode()
    coordinate_digest = sha256(encoded).hexdigest()
    stable_token = f"{species.slug}:{source_slug}:{political_slug}:{locality_slug}:coordinate-v2:{coordinate_digest}"
    return AdnaLocalityIdentity(
        namespace=f"{species.slug}:locality",
        stable_token=stable_token,
        locality_text=locality_text,
        political_entity=political_entity,
        source_anchor_tokens=(source_family, latitude_text, longitude_text),
    )


def _same_locality_display(first: AdnaSampleRecord, other: AdnaSampleRecord) -> bool:
    """Allow numeric spelling differences only for explicitly versioned anchors."""
    if (first.species_common_name, first.locality) != (
        other.species_common_name,
        other.locality,
    ):
        return False
    left, right = first.locality_identity, other.locality_identity
    if ":coordinate-v2:" not in left.stable_token:
        return left == right and first.coordinates == other.coordinates
    if (
        left.namespace,
        left.stable_token,
        left.locality_text,
        left.political_entity,
    ) != (
        right.namespace,
        right.stable_token,
        right.locality_text,
        right.political_entity,
    ):
        return False
    if len(left.source_anchor_tokens) != 3 or len(right.source_anchor_tokens) != 3:
        return False

    def anchor(identity: AdnaLocalityIdentity) -> tuple[object, ...]:
        family, latitude, longitude = identity.source_anchor_tokens
        return (family, _coordinate_identity(latitude), _coordinate_identity(longitude))

    return (
        anchor(left) == anchor(right)
        and anchor(left)[1:]
        == (
            _coordinate_identity(first.latitude_text),
            _coordinate_identity(first.longitude_text),
        )
        and anchor(right)[1:]
        == (
            _coordinate_identity(other.latitude_text),
            _coordinate_identity(other.longitude_text),
        )
        and (first.latitude, first.longitude, first.coordinate_confidence)
        == (other.latitude, other.longitude, other.coordinate_confidence)
        and _coordinate_identity(first.latitude_text)
        == _coordinate_identity(other.latitude_text)
        and _coordinate_identity(first.longitude_text)
        == _coordinate_identity(other.longitude_text)
    )


def summarize_sample_localities(
    samples: Iterable[AdnaSampleRecord],
) -> list[AdnaLocalitySummary]:
    """Aggregate species-aware samples into locality summaries."""
    grouped: dict[tuple[str, str, str, str, str], list[AdnaSampleRecord]] = defaultdict(
        list
    )
    for sample in samples:
        grouped[
            (
                sample.species_latin_name,
                sample.source_family,
                sample.sample_namespace,
                sample.locality_namespace,
                sample.locality_token,
            )
        ].append(sample)

    summaries: list[AdnaLocalitySummary] = []
    for records in grouped.values():
        records.sort(
            key=lambda record: (
                record.genetic_id,
                record.latitude_text,
                record.longitude_text,
            )
        )
        first = records[0]
        if any(not _same_locality_display(first, record) for record in records[1:]):
            raise ValueError(
                "Locality population has conflicting identity or display metadata"
            )
        locality = first.locality
        latitude_text, longitude_text = first.latitude_text, first.longitude_text
        datasets = tuple(
            sorted({dataset for record in records for dataset in record.datasets})
        )
        sample_ids = tuple(
            record.genetic_id
            for record in sorted(records, key=lambda item: item.genetic_id)
        )
        time_interval = merge_bp_intervals(
            *[
                (record.time_start_bp, record.time_end_bp)
                for record in records
                if record.time_start_bp is not None and record.time_end_bp is not None
            ]
        )
        summaries.append(
            AdnaLocalitySummary(
                identity=records[0].locality_identity,
                species_latin_name=records[0].species_latin_name,
                species_common_name=records[0].species_common_name,
                source_family=records[0].source_family,
                source_releases=tuple(
                    sorted({record.source_release for record in records})
                ),
                record_modalities=tuple(
                    sorted({record.record_modality for record in records})
                ),
                review_strengths=tuple(
                    sorted({record.review_strength for record in records})
                ),
                provenance_qualities=tuple(
                    sorted({record.provenance_quality for record in records})
                ),
                locality=locality,
                coordinates=AdnaCoordinate(
                    latitude=records[0].latitude,
                    longitude=records[0].longitude,
                    latitude_text=latitude_text,
                    longitude_text=longitude_text,
                    confidence=records[0].coordinate_confidence,
                ),
                sample_count=len(records),
                sample_ids=sample_ids,
                datasets=datasets,
                chronology=AdnaChronology(
                    original_text="Sample coverage hull (display only): "
                    + build_bp_interval_label(time_interval[0], time_interval[1])
                    if time_interval is not None
                    else "",
                    time_start_bp=time_interval[0]
                    if time_interval is not None
                    else None,
                    time_end_bp=time_interval[1] if time_interval is not None else None,
                    time_mean_bp=_mean_bp_from_interval(time_interval),
                    dating_basis="locality_sample_coverage",
                    evidence_class="locality_sample_coverage_hull",
                    precision_posture="display_coverage_only",
                ),
                sample_namespace=records[0].sample_namespace,
                sample_chronologies=tuple(
                    AdnaSampleChronologySupport(
                        sample_id=record.genetic_id,
                        chronology=record.chronology,
                        source_date_claims=record.merged_date_claims
                        if record.chronology.precision_posture
                        == "sample_coverage_envelope"
                        else (),
                        source_release=record.source_release,
                        provenance_path=record.chronology_provenance_path,
                        provenance_locator=record.chronology_provenance_locator,
                        provenance_excerpt=record.chronology_provenance_text,
                        provenance_kind=record.chronology_provenance_kind,
                        chronology_strength=record.chronology_strength,
                        normalization_status=record.chronology_normalization_status,
                        conflict_note=record.chronology_conflict_note,
                    )
                    for record in sorted(records, key=lambda item: item.genetic_id)
                ),
            )
        )

    summaries.sort(
        key=lambda item: (
            -item.sample_count,
            (item.locality or "").casefold(),
            item.species_latin_name,
            item.source_family,
            item.sample_namespace,
            item.identity.namespace,
            item.identity.stable_token,
        )
    )
    return summaries


def _slugify(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", value.strip().casefold())
    return normalized.strip("-") or "unknown"


def _mean_bp_from_interval(interval: tuple[int, int] | None) -> int | None:
    if interval is None:
        return None
    return midpoint_bp_year(interval[0], interval[1])


def locality_sample_intervals(
    locality: AdnaLocalitySummary,
) -> tuple[tuple[str, BpInterval], ...]:
    """Return source-owned sample supports, never an aggregate locality hull.

    Legacy single-sample summaries have the same support as their sole sample.
    Older multi-sample summaries lack occurrence ownership and remain unresolved.
    Missing, refused, reversed and negative source bounds never become zero.
    """
    supports = locality.sample_chronologies
    if not supports and locality.sample_count == 1 and len(locality.sample_ids) == 1:
        supports = (
            AdnaSampleChronologySupport(locality.sample_ids[0], locality.chronology),
        )
    allowed = set(locality.sample_ids)
    seen: set[str] = set()
    result: list[tuple[str, BpInterval]] = []
    for support in supports:
        if support.sample_id not in allowed or support.sample_id in seen:
            return ()
        seen.add(support.sample_id)
        semantics = support.chronology.as_temporal_semantics(
            source_family=locality.source_family
        )
        if semantics["comparability_posture"] not in {
            "numeric_interval",
            "numeric_interval_with_caveat",
        }:
            continue
        endpoints = (support.chronology.time_start_bp, support.chronology.time_end_bp)
        if any(
            value is not None
            and (isinstance(value, bool) or not isinstance(value, int))
            for value in endpoints
        ):
            continue
        try:
            interval = canonical_bp_interval(
                support.chronology.time_start_bp, support.chronology.time_end_bp
            )
        except InvalidBpIntervalError:
            continue
        if interval is not None:
            result.append((support.sample_id, interval))
    return tuple(result)


def mapping_sample_chronologies(
    locality: Mapping[str, object],
) -> tuple[AdnaSampleChronologySupport, ...]:
    """Validate serialized sample ownership without deriving any source dates."""
    identifiers = locality.get("sample_ids", locality.get("sample_record_ids", []))
    payloads = locality.get("sample_chronologies", [])
    if not isinstance(identifiers, (list, tuple)) or not all(
        isinstance(item, str) and bool(item.strip()) for item in identifiers
    ):
        raise TypeError("Sample chronology ownership requires explicit sample IDs")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Sample chronology ownership IDs must be unique")
    declared_count = locality.get("sample_count")
    if declared_count is not None and (
        type(declared_count) is not int or declared_count != len(identifiers)
    ):
        raise ValueError(
            "Sample chronology count must equal its explicit native ID population"
        )
    if not isinstance(payloads, (list, tuple)) or not all(
        isinstance(item, Mapping) for item in payloads
    ):
        raise TypeError("Sample chronology supports must be objects")
    allowed = set(identifiers)
    seen: set[str] = set()
    result: list[AdnaSampleChronologySupport] = []
    for payload in payloads:
        support = AdnaSampleChronologySupport.from_dict(payload)
        if support.sample_id not in allowed or support.sample_id in seen:
            raise ValueError(
                "Sample chronology support requires unique owned sample membership"
            )
        seen.add(support.sample_id)
        if not support.chronology.refusal_reason_code:
            canonical_bp_interval(
                support.chronology.time_start_bp, support.chronology.time_end_bp
            )
        result.append(support)
    return tuple(result)


def mapping_sample_intervals(
    locality: Mapping[str, object],
) -> tuple[tuple[AdnaSampleChronologySupport, BpInterval], ...]:
    """Read exact serialized sample ownership; never infer members from a hull."""
    try:
        supports = mapping_sample_chronologies(locality)
    except (TypeError, ValueError):
        return ()
    result: list[tuple[AdnaSampleChronologySupport, BpInterval]] = []
    for support in supports:
        semantics = support.chronology.as_temporal_semantics(
            source_family=optional_source_text(locality.get("source_family")) or ""
        )
        if semantics["comparability_posture"] not in {
            "numeric_interval",
            "numeric_interval_with_caveat",
        }:
            continue
        interval = canonical_bp_interval(
            support.chronology.time_start_bp, support.chronology.time_end_bp
        )
        if interval is not None:
            result.append((support, interval))
    return tuple(result)
