"""Conditional moment screen for represented AADR date-field evidence."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
import re
from typing import Literal

from .chronology import AadrChronologyEvidence
from .reconciliation import AadrReconciledRecord

_CALENDAR = re.compile(
    r"^\s*([1-9][0-9]{0,8})\s*(calBCE|calCE)?\s*-\s*"
    r"([1-9][0-9]{0,8})\s*(calBCE|calCE)\s*(?:\([^()]+\))?\s*$"
)


@dataclass(frozen=True, slots=True)
class ConditionalMomentScreen:
    """A conditional mathematical screen, never a chronology admission.

    A flag assumes the interval contains at least 95% of the same law whose
    mean and standard deviation appear in the numeric fields. Neither premise
    is authenticated by this computation; a non-flag does not prove agreement.
    """

    status: Literal["unresolved", "conditional_flag", "not_flagged"]
    reason: str
    interval_bp: tuple[int, int] | None = None
    mass_upper_bound: Fraction | None = None
    distance: Fraction | None = None
    stddev_upper_bound: Fraction | None = None


def _calendar_interval(text: str) -> tuple[int, int] | None:
    match = _CALENDAR.fullmatch(text)
    if match is None:
        return None
    first, first_era, second, second_era = match.groups()
    first_era = first_era or second_era

    def to_bp(year: str, era: str) -> int:
        return 1949 + int(year) if era == "calBCE" else 1950 - int(year)

    earlier, later = to_bp(first, first_era), to_bp(second, second_era)
    if earlier < later:
        return None
    return later, earlier


def _moment_bound(distance: Fraction, variance: Fraction) -> Fraction:
    if distance <= 0 or variance < 0:
        raise ValueError("a positive distance and nonnegative variance are required")
    return variance / (variance + distance**2)


def _supported_numeric_precision(value: Decimal) -> bool:
    digits = value.as_tuple()
    exponent = digits.exponent
    return (
        isinstance(exponent, int)
        and len(digits.digits) <= 100
        and abs(exponent) <= 100
        and abs(value) <= 10**9
    )


def screen_date_moments(evidence: AadrChronologyEvidence) -> ConditionalMomentScreen:
    """Screen one direct IntCal20 tuple using the audit's stated allowances.

    The text interval is expanded two years at each endpoint, the mean can
    move one year and the standard deviation is increased by one year. The
    conventional laboratory age inside parentheses is not substituted.
    """
    if evidence.date_method.raw_value != "Direct: IntCal20":
        return ConditionalMomentScreen("unresolved", "unsupported_method")
    mean = evidence.date_mean_bp.parsed_value
    std = evidence.date_stddev_bp.parsed_value
    if mean is None or std is None or std < 0:
        return ConditionalMomentScreen("unresolved", "missing_or_invalid_moments")
    if not all(_supported_numeric_precision(value) for value in (mean, std)):
        return ConditionalMomentScreen("unresolved", "numeric_precision_outside_screen")
    interval = _calendar_interval(evidence.full_date.raw_value)
    if interval is None:
        return ConditionalMomentScreen("unresolved", "unsupported_calendar_interval")
    lower, upper = interval
    mean_q = Fraction(mean)
    distance = max(Fraction(lower) - mean_q, mean_q - Fraction(upper), Fraction(0))
    distance = max(distance - 3, Fraction(0))
    variance = (Fraction(std) + 1) ** 2
    bound = Fraction(1) if not distance else _moment_bound(distance, variance)
    status: Literal["conditional_flag", "not_flagged"] = (
        "conditional_flag" if bound < Fraction(19, 20) else "not_flagged"
    )
    return ConditionalMomentScreen(
        status,
        "same_law_and_coverage_unverified",
        interval,
        bound,
        distance,
        Fraction(std) + 1,
    )


def screen_reconciled_date_moments(
    record: AadrReconciledRecord,
) -> ConditionalMomentScreen:
    """Refuse conflicting panel chronologies before screening their shared tuple."""
    if record.chronology_status == "conflict" or len(record.chronology_groups) != 1:
        return ConditionalMomentScreen(
            "unresolved", "conflicting_or_missing_panel_chronology"
        )
    return screen_date_moments(record.chronology_groups[0].evidence)
