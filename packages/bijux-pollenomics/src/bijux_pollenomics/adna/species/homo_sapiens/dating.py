"""AADR dating-method evidence and source-supported chronology."""

from __future__ import annotations

from collections.abc import Mapping
import re

from bijux_pollenomics.adna.domain.models import AdnaChronology
from bijux_pollenomics.adna.species.homo_sapiens_schema import (
    sample_time_input_reason,
    sample_time_interval,
    sample_time_label,
    schema_value,
)
from bijux_pollenomics.core.temporal_semantics import admit_bp_interval

from .text import clean_text


def sample_chronology(
    row: Mapping[str, str], schema: Mapping[str, str | None]
) -> AdnaChronology:
    """Preserve the source method and only admit supported calendar intervals."""
    method = clean_text(schema_value(row, schema, "date_method"))
    method_folded = method.casefold()
    is_context = bool(re.match(r"^context(?:\s*:|\s*\()", method_folded))
    is_direct = bool(re.match(r"^direct(?:\s*:|\s*\()", method_folded))
    source_time_interval = (
        _context_calendar_interval(clean_text(schema_value(row, schema, "full_date")))
        if is_context
        else sample_time_interval(row, schema)
        if is_direct
        else None
    )
    input_reason = sample_time_input_reason(row, schema)
    source_mean = clean_text(schema_value(row, schema, "date_mean_bp"))
    if (
        is_context
        and source_time_interval is not None
        and not input_reason
        and source_mean not in ("", "..")
    ):
        # Allow whole-year rounding and the conventional BCE epoch offset.
        midpoint = sum(source_time_interval) / 2
        if abs(float(source_mean.replace(",", "")) - midpoint) > 2:
            input_reason = "source_date_mean_conflict"
    if input_reason:
        source_time_interval = None
    time_admission = admit_bp_interval(
        source_time_interval[0] if source_time_interval is not None else None,
        source_time_interval[1] if source_time_interval is not None else None,
    )
    time_interval = time_admission.as_tuple()
    return AdnaChronology(
        original_text=(
            sample_time_label(row, schema)
            if is_direct
            else clean_text(schema_value(row, schema, "full_date"))
        ),
        time_start_bp=time_interval[0] if time_interval is not None else None,
        time_end_bp=time_interval[1] if time_interval is not None else None,
        time_mean_bp=(
            (time_interval[0] + time_interval[1]) // 2
            if time_interval is not None
            else None
        ),
        date_stddev_bp=clean_text(schema_value(row, schema, "date_stddev_bp")),
        source_mean_bp_text=clean_text(schema_value(row, schema, "date_mean_bp")),
        dating_basis=(
            "archaeological_context"
            if is_context
            else dating_basis(row, schema, source_time_interval)
            if is_direct
            else "unknown"
        ),
        evidence_class=(
            "archaeological_context_date"
            if is_context
            else "direct_radiocarbon_date"
            if is_direct
            else "unresolved"
        ),
        precision_posture=(
            "contextual_interval"
            if is_context and time_interval is not None
            else "broad_period_only"
            if is_context
            else "sample_approximate_or_modeled"
            if is_direct
            and time_interval is not None
            and (
                "warning" in method_folded
                or "caution" in method_folded
                or "failed" in method_folded
            )
            else "sample_precise_interval"
            if is_direct and time_interval is not None
            else "unresolved"
        ),
        source_date_method=method,
        refusal_reason_code=input_reason or time_admission.refusal_reason_code,
    )


def _context_calendar_interval(text: str) -> tuple[int, int] | None:
    """Use explicit whole-year calendar bounds only; ambiguous labels stay text."""
    match = re.fullmatch(
        r"\s*(\d{1,5})\s*[-–]\s*(\d{1,5})\s*(?:cal\s*)?(BCE|CE)\s*", text, re.IGNORECASE
    )
    if match is None:
        return None
    first, last = int(match.group(1)), int(match.group(2))
    if first < 1 or last < 1:
        return None
    if match.group(3).casefold() == "bce":
        if first < last:
            return None
        return (last + 1949, first + 1949)
    if first > last or last > 1950:
        return None
    return (1950 - last, 1950 - first)


def dating_basis(
    row: Mapping[str, str],
    schema: Mapping[str, str | None],
    time_interval: tuple[int, int] | None,
) -> str:
    """Classify chronology evidence without coercing absent time to zero."""
    if time_interval is not None and clean_text(
        schema_value(row, schema, "date_stddev_bp")
    ):
        return "bp_mean_and_stddev"
    if time_interval is not None:
        return "bp_window"
    if clean_text(schema_value(row, schema, "full_date")):
        return "archaeological_period"
    return "unknown"
