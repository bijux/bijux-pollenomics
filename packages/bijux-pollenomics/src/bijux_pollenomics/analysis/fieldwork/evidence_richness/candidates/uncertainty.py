"""Describe coordinate, identity, and source-position uncertainty."""

from __future__ import annotations

from collections.abc import Sequence
import re

from ..models import (
    LakeEvidenceSourceAnchor,
    _COORDINATE_SPREAD_FLAG_KM,
    _LAKE_MATCH_DISTANCE_KM,
    _POSITION_NOTE_PATTERNS,
    _LakeSourcePoint,
)

__all__ = []


def _base_ambiguity_flags(
    points: Sequence[_LakeSourcePoint], coordinate_spread_km: float
) -> tuple[str, ...]:
    flags: set[str] = set()
    if len({source_point.cleaned_name for source_point in points}) > 1:
        flags.add("source_name_variants")
    if coordinate_spread_km >= _COORDINATE_SPREAD_FLAG_KM:
        flags.add("source_coordinate_spread")
    if coordinate_spread_km > _LAKE_MATCH_DISTANCE_KM:
        flags.add("linked_coordinates_span_beyond_match_distance")
    if any(source_point.position_note for source_point in points):
        flags.add("source_position_note")
    return tuple(sorted(flags))


def _build_lake_label(
    lake_name: str,
    *,
    latitude: float,
    longitude: float,
    duplicate_name_count: int,
    ambiguity_flags: tuple[str, ...],
) -> str:
    if duplicate_name_count > 1 or ambiguity_flags:
        return f"{lake_name} ({latitude:.6f}, {longitude:.6f})"
    return lake_name


def _build_ambiguity_note(
    *,
    duplicate_name_count: int,
    coordinate_spread_km: float,
    ambiguity_flags: tuple[str, ...],
    source_anchors: Sequence[LakeEvidenceSourceAnchor],
    lake_name_status: str = "",
) -> str:
    parts: list[str] = []
    if "duplicate_sweden_name" in ambiguity_flags:
        parts.append(
            f"{duplicate_name_count} Sweden candidates share this cleaned lake name."
        )
    if "source_coordinate_spread" in ambiguity_flags:
        parts.append(
            f"Source coordinates span {coordinate_spread_km:.2f} km inside this candidate."
        )
    if "linked_coordinates_span_beyond_match_distance" in ambiguity_flags:
        parts.append(
            f"The {_LAKE_MATCH_DISTANCE_KM:g} km limit applies to each link between same-name records."
        )
    if "source_name_variants" in ambiguity_flags:
        parts.append(
            "Source records use more than one lake name form for this candidate."
        )
    if "non_official_registry_name" in ambiguity_flags and lake_name_status:
        parts.append(
            "Lake naming falls back to a non-register registry label "
            f"({lake_name_status})."
        )
    if "source_position_note" in ambiguity_flags:
        parts.extend(
            sorted(
                {
                    anchor.position_note
                    for anchor in source_anchors
                    if anchor.position_note
                }
            )
        )
    if any(
        anchor.source_note is not None and anchor.position_note is None
        for anchor in source_anchors
    ):
        parts.append("Unclassified site notes are retained in the source evidence.")
    return " ".join(parts)


def _normalize_note_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\r", " ").replace("\n", " ")).strip()


def _note_signals_position_uncertainty(note: str) -> bool:
    return any(pattern.search(note) for pattern in _POSITION_NOTE_PATTERNS)


def _reported_position_warning(note: str | None) -> str | None:
    if note is None:
        return None
    normalized = _normalize_note_text(note)
    return normalized if _note_signals_position_uncertainty(normalized) else None
