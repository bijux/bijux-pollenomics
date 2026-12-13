"""Exact source-coordinate identity for AADR sample reconciliation."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from bijux_pollenomics.adna.domain.models import AdnaSampleRecord


def _source_coordinate(text: str, value: float | None) -> Decimal | None:
    """Retain exact source decimals; unlabelled values retain exact binary64."""
    if not text:
        if value is None:
            return None
        parsed = Decimal.from_float(value)
        if not parsed.is_finite():
            raise ValueError("AADR source coordinate is invalid")
        return parsed
    try:
        parsed = Decimal(text)
        if not parsed.is_finite() or value is None or float(parsed) != value:
            raise ValueError("AADR source coordinate differs from numeric value")
        return parsed
    except (InvalidOperation, OverflowError) as error:
        raise ValueError("AADR source coordinate is invalid") from error


def source_location(sample: AdnaSampleRecord) -> tuple[Decimal | None, Decimal | None]:
    """Compare source values before float narrowing, ignoring decimal formatting."""
    return (
        _source_coordinate(sample.latitude_text, sample.latitude),
        _source_coordinate(sample.longitude_text, sample.longitude),
    )
