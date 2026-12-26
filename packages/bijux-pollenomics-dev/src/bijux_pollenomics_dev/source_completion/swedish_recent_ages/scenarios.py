"""Describe coherent fixed shifts without treating them as dated alternatives."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction
import math
from typing import Any

from bijux_pollenomics.analysis.lra.materialization.models import canonical_bytes

from .claims import classify_claim


def _fraction(value: object) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("A finite source number is required")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("A finite source number is required")
    return Fraction(value)


def _window(value: Fraction, edges: tuple[int, ...]) -> str:
    if value < 0:
        return "post_1950_source_point"
    for lower, upper in zip(edges[:-1], edges[1:], strict=True):
        if lower <= value < upper:
            return f"{lower}-{upper}"
    return "outside_declared_windows"


def uniform_shift_scenario(
    entries: Sequence[tuple[Mapping[str, Any], Mapping[str, Any]]],
    *,
    model: Mapping[str, Any],
    expected_sample_ids: frozenset[str],
    shift: Fraction,
    edges: tuple[int, ...],
) -> dict[str, Any]:
    """Apply one exact represented offset to every point of one source model.

    The caller must obtain scoped source-use authority before providing ages.
    Source order and within-model differences remain unchanged. This arithmetic
    does not assert that the offset is a plausible dating alternative, that the
    source model is selected, or that its intervals support the point windows.
    """
    chronology_id = model.get("chronology_id")
    model_payload = model.get("source_payload")
    unit_id = model.get("collection_unit_id")
    if (
        not isinstance(chronology_id, str)
        or not chronology_id
        or not isinstance(model_payload, dict)
        or type(model_payload.get("chronologyid")) is not int
        or model_payload["chronologyid"] <= 0
        or not isinstance(unit_id, str)
        or not unit_id.startswith("neotoma:collection-unit:")
        or not unit_id.removeprefix("neotoma:collection-unit:").isascii()
        or not unit_id.removeprefix("neotoma:collection-unit:").isdecimal()
        or unit_id.removeprefix("neotoma:collection-unit:").startswith("0")
        or chronology_id
        != f"neotoma:chronology:{unit_id.removeprefix('neotoma:collection-unit:')}:{model_payload['chronologyid']}"
        or not isinstance(expected_sample_ids, frozenset)
        or not expected_sample_ids
        or any(not isinstance(value, str) or not value for value in expected_sample_ids)
        or not isinstance(shift, Fraction)
        or len(edges) != 26
        or any(type(edge) is not int for edge in edges)
        or edges[:2] != (0, 100)
        or any(a >= b for a, b in zip(edges[:-1], edges[1:], strict=True))
    ):
        raise ValueError(
            "A model, exact uniform shift and 25 ordered windows are required"
        )
    seen: set[str] = set()
    owner: tuple[object, ...] | None = None
    ordered = []
    for sample, claim in entries:
        sid = sample.get("sample_id")
        native_claim = claim.get("source_payload")
        if (
            not isinstance(sid, str)
            or not sid
            or sid in seen
            or claim.get("subject_type") != "sample"
            or claim.get("subject_id") != sid
            or claim.get("chronology_id") != chronology_id
            or not isinstance(native_claim, dict)
            or type(native_claim.get("chronologyid")) is not int
            or native_claim["chronologyid"] != model_payload["chronologyid"]
            or any(
                claim.get(k) != sample.get(k)
                for k in ("site_id", "collection_unit_id", "dataset_id", "country_code")
            )
            or claim.get("source_age_type") != "Calibrated radiocarbon years BP"
            or any(
                model.get(k) != sample.get(k)
                for k in ("site_id", "collection_unit_id", "country_code")
            )
        ):
            raise ValueError("Source sample or chronology owner differs")
        current_owner = tuple(
            sample.get(k)
            for k in ("site_id", "collection_unit_id", "dataset_id", "country_code")
        )
        if owner is not None and owner != current_owner:
            raise ValueError("Scenario cannot combine source datasets")
        owner = current_owner
        seen.add(sid)
        classification = classify_claim(claim)
        if classification not in {
            "negative_source_point",
            "nonnegative_point_crossing_zero",
            "nonnegative_source_point",
        }:
            raise ValueError("Source claim does not support a finite calendar point")
        point = _fraction(claim.get("source_age_value"))
        native_sample = sample.get("source_payload")
        if not isinstance(native_sample, dict) or canonical_bytes(
            native_sample.get("depth")
        ) != canonical_bytes(sample.get("source_depth")):
            raise ValueError("Sample depth differs from its source payload")
        depth = _fraction(sample.get("source_depth"))
        shifted = point + shift
        younger = claim.get("source_age_younger")
        older = claim.get("source_age_older")
        bounds = (
            None
            if younger is None and older is None
            else (_fraction(younger), _fraction(older))
        )
        ordered.append((depth, sid, point, shifted, bounds))
    if not ordered:
        raise ValueError("A source model requires at least one sample")
    if frozenset(seen) != expected_sample_ids:
        raise ValueError("Scenario sample roster differs from the source model")
    ordered.sort(key=lambda row: (row[0], row[1]))
    return {
        "chronology_id": chronology_id,
        "shift_bp": str(shift),
        "shift_scope": "one_uniform_mathematical_offset_for_all_source_points",
        "window_edges_bp": list(edges),
        "plausibility": "not_assessed",
        "chronology_selected": False,
        "scientific_admission": False,
        "samples": [
            {
                "sample_id": sid,
                "source_depth": str(depth),
                "original_point_bp": str(point),
                "shifted_point_bp": str(shifted),
                "original_interval_bp": None
                if bounds is None
                else [str(value) for value in bounds],
                "shifted_interval_bp": None
                if bounds is None
                else [str(value + shift) for value in bounds],
                "original_window": _window(point, edges),
                "shifted_window": _window(shifted, edges),
                "shift_to_0_bp": str(-point),
                "shift_to_100_bp": str(Fraction(100) - point),
            }
            for depth, sid, point, shifted, bounds in ordered
        ],
    }
