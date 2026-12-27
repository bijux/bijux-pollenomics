"""Preserve declared decimal pairing identities until admission."""

from __future__ import annotations

from decimal import Decimal
import json
import math
from typing import Any

from ..engine.errors import LRARefusal


class DeclaredFloat(float):
    """A JSON binary64 value accompanied by its exact decimal token."""

    declared_decimal: Decimal

    def __new__(cls, token: str) -> DeclaredFloat:
        value = super().__new__(cls, token)
        value.declared_decimal = Decimal(token)
        return value


def _exact(value: int | float) -> Decimal:
    if isinstance(value, DeclaredFloat):
        return value.declared_decimal
    if isinstance(value, int):
        return Decimal(value)
    return Decimal.from_float(value)


def validate_pairing_coordinates(payload: dict[str, Any]) -> None:
    """Refuse distinct declared decimal coordinates that collapse when paired.

    Ordinary API floats retain their represented binary64 identities. No decimal
    digits already lost by a caller are inferred or reconstructed.
    """
    if payload.get("operation") not in {"love", "lra", "series"}:
        return
    regional = payload.get("regional")
    local = payload.get("local")
    if not isinstance(regional, dict) or not isinstance(local, dict):
        return
    left = regional.get("samples")
    right = local.get("samples")
    if not isinstance(left, (list, tuple)) or not isinstance(right, (list, tuple)):
        return
    represented: dict[float, set[Decimal]] = {}
    for row in left:
        if not isinstance(row, dict):
            continue
        value = row.get("coordinate")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        try:
            numeric = float(value)
        except (OverflowError, ValueError):
            continue
        if math.isfinite(numeric):
            if numeric == 0 and _exact(value) != 0:
                raise LRARefusal(
                    "inexact_pairing_coordinate",
                    "A nonzero declared coordinate underflows to binary64 zero",
                )
            represented.setdefault(numeric, set()).add(_exact(value))
    for peer in right:
        if not isinstance(peer, dict):
            continue
        value = peer.get("coordinate")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        try:
            numeric = float(value)
        except (OverflowError, ValueError):
            continue
        if math.isfinite(numeric) and numeric == 0 and _exact(value) != 0:
            raise LRARefusal(
                "inexact_pairing_coordinate",
                "A nonzero declared coordinate underflows to binary64 zero",
            )
        if numeric in represented and represented[numeric] != {_exact(value)}:
            raise LRARefusal(
                "inexact_pairing_coordinate",
                "Distinct declared decimal coordinates collapse to one binary64 pairing value",
            )


def canonical_with_declared_decimals(value: object) -> str:
    """Keep otherwise-lost decimal values in an owned batch request snapshot."""
    if isinstance(value, DeclaredFloat):
        if not math.isfinite(value):
            raise ValueError("Nonfinite JSON value")
        ordinary = json.dumps(float(value), allow_nan=False)
        return (
            ordinary
            if Decimal(ordinary) == value.declared_decimal
            else str(value.declared_decimal)
        )
    if isinstance(value, (list, tuple)):
        return (
            "["
            + ",".join(canonical_with_declared_decimals(item) for item in value)
            + "]"
        )
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            raise TypeError("JSON object keys must be strings")
        return (
            "{"
            + ",".join(
                json.dumps(key) + ":" + canonical_with_declared_decimals(value[key])
                for key in sorted(value)
            )
            + "}"
        )
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
