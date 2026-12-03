"""Strict source-coordinate parsing without geographic inference."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import math

from .models import AadrCoordinateEvidence, CoordinateStatus


def parse_aadr_coordinates(
    latitude_raw: str, longitude_raw: str
) -> AadrCoordinateEvidence:
    """Parse a coordinate pair while preserving missing, invalid, and zero values."""
    latitude_token = latitude_raw.strip()
    longitude_token = longitude_raw.strip()
    latitude_missing = _is_missing_token(latitude_token)
    longitude_missing = _is_missing_token(longitude_token)
    if latitude_missing and longitude_missing:
        return _refusal(latitude_raw, longitude_raw, "missing")
    if latitude_missing or longitude_missing:
        return _refusal(latitude_raw, longitude_raw, "partial")
    try:
        latitude = float(latitude_token)
        longitude = float(longitude_token)
    except ValueError:
        return _refusal(latitude_raw, longitude_raw, "invalid_numeric")
    if not math.isfinite(latitude) or not math.isfinite(longitude):
        return _refusal(latitude_raw, longitude_raw, "non_finite")
    exact_latitude = _decimal_coordinate(latitude_token)
    exact_longitude = _decimal_coordinate(longitude_token)
    if exact_latitude is None or exact_longitude is None:
        return _refusal(latitude_raw, longitude_raw, "precision_loss")
    if not -90 <= exact_latitude <= 90 or not -180 <= exact_longitude <= 180:
        return _refusal(latitude_raw, longitude_raw, "out_of_range")
    if (latitude == 0 and exact_latitude != 0) or (
        longitude == 0 and exact_longitude != 0
    ):
        return _refusal(latitude_raw, longitude_raw, "precision_loss")
    return AadrCoordinateEvidence(
        latitude_raw=latitude_raw,
        longitude_raw=longitude_raw,
        latitude=latitude,
        longitude=longitude,
        status="admitted",
    )


def _is_missing_token(value: str) -> bool:
    return not value or value == ".."


def _decimal_coordinate(token: str) -> Decimal | None:
    """Keep exact source magnitude, including zero with a very large exponent."""
    try:
        value = Decimal(token.strip())
        return value if value.is_finite() else None
    except InvalidOperation:
        mantissa = token.lower().split("e", 1)[0]
        digits = [int(character) for character in mantissa if character.isdecimal()]
        try:
            if digits and all(digit == 0 for digit in digits) and float(token) == 0:
                return Decimal(0)
        except (ValueError, OverflowError):
            pass
        return None


def _refusal(
    latitude_raw: str,
    longitude_raw: str,
    status: CoordinateStatus,
) -> AadrCoordinateEvidence:
    return AadrCoordinateEvidence(
        latitude_raw=latitude_raw,
        longitude_raw=longitude_raw,
        latitude=None,
        longitude=None,
        status=status,
    )


__all__ = ["parse_aadr_coordinates"]
