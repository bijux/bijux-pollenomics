"""AADR dating-method evidence and source-supported chronology."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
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

# Source-reported method texts admitted by explicit review of the captured
# Swedish and Danish v66 rows. Unlisted global release variants stay unresolved.
_DIRECT_PRECISE = frozenset(
    {
        "direct: intcal20",
        "direct: intcal13",
        "direct: shcal20",
    }
)
_DIRECT_CAVEATED = frozenset(
    {
        "direct (warning: missing lab code): intcal20",
        "direct (warning check if marine correction required): intcal20",
        "direct: intcal20 (r_combine)",
        "direct: intcal20 date with freshwater correction per authors",
        "direct (warning missing lab code, missing uncalibrated date, need to change to intcal20): intcal13",
        "direct: intcal20 combination date with freshwater correction per authors",
        "direct: intcal13 (warning: no unclibrated date, lab code)",
        "direct: intcal20, r_combine",
        "direct (warning no laboratory code): intcal20",
        "direct (warning: missing radiocarbon date id): intcal20",
        "direct: union of dates calibrated by intcal20; r_combine chi-squared-test failed at p<0.000012",
        "direct: intcal20 (marine 1 8%; marine 20)",
    }
)
_CONTEXT_METHODS = {
    "context: archaeological": (
        "archaeological_context_date",
        "archaeological_context",
    ),
    "context: direct dates from individuals at same site": (
        "archaeological_context_date",
        "archaeological_context",
    ),
    "context: date from same context of 5710-5540 calbce (6608±47 bp, uba-38242)": (
        "archaeological_context_date",
        "archaeological_context",
    ),
    "context: historical": ("historical_or_recent_date", "historical_attribution"),
    "context (warning: guess based on external source material)": (
        "broad_period_label",
        "relative_period",
    ),
}


def sample_chronology(
    row: Mapping[str, str], schema: Mapping[str, str | None]
) -> AdnaChronology:
    """Preserve the source method and only admit supported calendar intervals."""
    method = clean_text(schema_value(row, schema, "date_method"))
    method_folded = method.casefold()
    context = _CONTEXT_METHODS.get(method_folded)
    is_context = context is not None
    is_direct = method_folded in _DIRECT_PRECISE or method_folded in _DIRECT_CAVEATED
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
    deviation = clean_text(schema_value(row, schema, "date_stddev_bp"))
    # A whole-year display may collapse positive source uncertainty to one year.
    rounded_uncertainty = (
        is_direct
        and time_interval is not None
        and time_interval[0] == time_interval[1]
        and deviation not in ("", "..")
        and Decimal(deviation.replace(",", "")) > 0
    )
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
        date_stddev_bp=deviation,
        source_mean_bp_text=clean_text(schema_value(row, schema, "date_mean_bp")),
        dating_basis=(
            context[1]
            if context is not None
            else dating_basis(row, schema, source_time_interval)
            if is_direct
            else "unknown"
        ),
        evidence_class=(
            context[0]
            if context is not None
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
                method_folded in _DIRECT_CAVEATED
                or rounded_uncertainty
                or deviation in ("", "..")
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
    deviation = clean_text(schema_value(row, schema, "date_stddev_bp"))
    if time_interval is not None and deviation not in ("", ".."):
        return "bp_mean_and_stddev"
    if time_interval is not None:
        return "bp_window"
    if clean_text(schema_value(row, schema, "full_date")):
        return "archaeological_period"
    return "unknown"
