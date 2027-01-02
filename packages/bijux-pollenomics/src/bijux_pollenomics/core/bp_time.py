from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
import math
import re

BP_WINDOW_PATTERN = re.compile(
    r"(?P<start>-?\d+)\s*-\s*(?P<end>-?\d+)\s*BP", re.IGNORECASE
)


def _parse_finite_number(value: object) -> float | None:
    candidate = str(value).strip()
    if not candidate or "_" in candidate:
        return None
    if (
        "," in candidate
        and re.fullmatch(
            r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d*)?(?:[eE][+-]?\d+)?",
            candidate,
        )
        is None
    ):
        return None
    try:
        ungrouped = candidate.replace(",", "")
        number = float(ungrouped)
        if not math.isfinite(number) or (number == 0 and Decimal(ungrouped) != 0):
            return None
        return number
    except (InvalidOperation, ValueError, OverflowError):
        return None


def parse_numeric_bp_year(value: object) -> int | None:
    """Parse a finite numeric value, using three-digit comma groups when present.

    Signed and exponential values are permitted; underscores are not a source
    numeric grouping. Rounding uses Python's
    nearest-integer, ties-to-even rule. This parser does not establish whether
    a signed value is admissible for a particular source or temporal profile.
    """
    text = str(value).strip()
    if _parse_finite_number(text) is None:
        return None
    # Round the admitted source spelling, not a binary64 approximation of it.
    return int(
        Decimal(text.replace(",", "")).to_integral_value(rounding=ROUND_HALF_EVEN)
    )


def clamp_bp_year(value: int | None, *, minimum: int = 0) -> int | None:
    """Clamp a BP year to a stable lower bound."""
    if value is None:
        return None
    return max(minimum, value)


def normalize_bp_interval(
    start_bp: int | None, end_bp: int | None
) -> tuple[int, int] | None:
    """Return a BP interval ordered from younger to older."""
    if start_bp is None or end_bp is None:
        return None
    return (min(start_bp, end_bp), max(start_bp, end_bp))


def build_bp_interval_label(start_bp: int | None, end_bp: int | None) -> str:
    """Render an ordered range or a point label; window parsing accepts ranges only."""
    interval = normalize_bp_interval(start_bp, end_bp)
    if interval is None:
        return ""
    if interval[0] == interval[1]:
        return f"{interval[0]} BP"
    return f"{interval[0]}-{interval[1]} BP"


def derive_bp_interval_from_mean_and_stddev(
    mean_bp: object,
    stddev_bp: object,
    *,
    sigma_multiplier: float = 2.0,
) -> tuple[int, int] | None:
    """Scale a finite nonnegative sigma and round each endpoint once.

    The default is a two-sigma approximation, not a source-specific confidence
    statement. Missing, invalid or negative sigma gives no interval; explicit
    zero sigma yields a point after output rounding.
    """
    mean_value = _parse_finite_number(mean_bp)
    stddev_value = _parse_finite_number(stddev_bp)
    if (
        mean_value is None
        or stddev_value is None
        or stddev_value < 0
        or not math.isfinite(sigma_multiplier)
        or sigma_multiplier < 0
    ):
        return None
    margin = stddev_value * sigma_multiplier
    lower, upper = mean_value - margin, mean_value + margin
    if not math.isfinite(lower) or not math.isfinite(upper):
        return None
    return (int(round(lower)), int(round(upper)))


def midpoint_bp_year(start_bp: int | None, end_bp: int | None) -> int | None:
    """Return the midpoint of a BP interval when both bounds are known."""
    interval = normalize_bp_interval(start_bp, end_bp)
    if interval is None:
        return None
    # Integer division retains the exact endpoints and avoids float overflow.
    quotient, remainder = divmod(interval[0] + interval[1], 2)
    return quotient + (remainder if quotient % 2 else 0)


def merge_bp_intervals(*intervals: tuple[int, int] | None) -> tuple[int, int] | None:
    """Merge multiple BP intervals into one union interval."""
    normalized = [interval for interval in intervals if interval is not None]
    if not normalized:
        return None
    return (
        min(start for start, _ in normalized),
        max(end for _, end in normalized),
    )


def mean_bp_year_from_interval(interval: tuple[int, int] | None) -> int | None:
    """Return the midpoint of one interval."""
    if interval is None:
        return None
    return midpoint_bp_year(interval[0], interval[1])


def parse_bp_window_label(value: object) -> tuple[int, int] | None:
    """Parse a range-only BP window label such as `0-100 BP`; points are not windows."""
    text = str(value).strip()
    match = BP_WINDOW_PATTERN.fullmatch(text)
    if match is None:
        return None
    return normalize_bp_interval(
        parse_numeric_bp_year(match.group("start")),
        parse_numeric_bp_year(match.group("end")),
    )


def sqrt_uniform_interval_width(stddev_bp: object) -> float | None:
    """Return the full width implied by a uniform-distribution sigma."""
    stddev_value = _parse_finite_number(stddev_bp)
    if stddev_value is None or stddev_value < 0:
        return None
    width = stddev_value * math.sqrt(12)
    return width if math.isfinite(width) else None


__all__ = [
    "BP_WINDOW_PATTERN",
    "build_bp_interval_label",
    "clamp_bp_year",
    "derive_bp_interval_from_mean_and_stddev",
    "mean_bp_year_from_interval",
    "merge_bp_intervals",
    "midpoint_bp_year",
    "normalize_bp_interval",
    "parse_bp_window_label",
    "parse_numeric_bp_year",
    "sqrt_uniform_interval_width",
]
