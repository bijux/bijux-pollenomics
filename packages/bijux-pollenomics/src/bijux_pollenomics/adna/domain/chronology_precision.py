"""Recognize source-reported uncertainty before assigning chronology precision."""

from decimal import Decimal, InvalidOperation
import re

_APPROXIMATION = re.compile(
    r"(?:~|\b(?:ca\.?|circa|about|around|approx\.?|approximately)(?=\s|\d|$))",
    re.IGNORECASE,
)


def source_reports_uncertainty(text: str, stddev_bp: str) -> bool:
    """Keep approximation wording and nonzero or uninterpretable deviations caveated."""
    if _APPROXIMATION.search(text):
        return True
    if not stddev_bp.strip():
        return False
    try:
        deviation = Decimal(stddev_bp)
    except InvalidOperation:
        return True
    return not deviation.is_finite() or deviation != 0
