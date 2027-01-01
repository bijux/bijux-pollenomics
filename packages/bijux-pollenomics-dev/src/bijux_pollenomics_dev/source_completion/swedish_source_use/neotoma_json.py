"""Keep exact finite JSON values distinct from their captured source bytes."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import json
from typing import Any


def _reject_constant(_value: str) -> None:
    raise ValueError("Neotoma source JSON contains a non-finite numeric constant")


def unique_neotoma_members(items: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate object keys before their source identities are lost."""
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise ValueError("Neotoma source JSON contains duplicate members")
        result[key] = value
    return result


def decode_neotoma_source(content: bytes | str) -> dict[str, Any]:
    """Decode correspondence values without binary rounding or ID coercion.

    Integers remain integers; decimal tokens become exact Decimal values.
    Callers retain and hash the original bytes, which remain the authority for
    spelling, source precision and provenance. This view grants no source use.
    """
    try:
        value = json.loads(
            content,
            parse_float=Decimal,
            parse_constant=_reject_constant,
            object_pairs_hook=unique_neotoma_members,
        )
    except (
        UnicodeError,
        json.JSONDecodeError,
        InvalidOperation,
        RecursionError,
    ) as error:
        raise ValueError("Neotoma source JSON cannot be decoded") from error
    if not isinstance(value, dict):
        raise ValueError("Neotoma source JSON must be an object")
    return value


def equal_native_json(left: Any, right: Any) -> bool:
    """Compare exact numeric values without conflating other JSON scalar types."""
    if type(left) is bool or type(right) is bool:
        return type(left) is bool and type(right) is bool and left == right
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(
            equal_native_json(value, right[key]) for key, value in left.items()
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            equal_native_json(a, b) for a, b in zip(left, right, strict=True)
        )
    if isinstance(left, (int, float, Decimal)) and isinstance(
        right, (int, float, Decimal)
    ):
        return (
            Decimal(left).is_finite() and Decimal(right).is_finite() and left == right
        )
    return type(left) is type(right) and left == right


def native_json_text(value: Any) -> str:
    """Write finite support values as JSON numbers without rounding Decimals.

    This is a derived support view, not a reconstruction of captured tokens.
    Missing fields and explicit nulls retain their distinct representations.
    """
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("Neotoma support JSON requires finite numbers")
        return str(value)
    if isinstance(value, dict):
        if any(type(key) is not str for key in value):
            raise ValueError("Neotoma support JSON requires text member names")
        return (
            "{"
            + ", ".join(
                f"{json.dumps(key)}: {native_json_text(value[key])}"
                for key in sorted(value)
            )
            + "}"
        )
    if isinstance(value, list):
        return "[" + ", ".join(native_json_text(item) for item in value) + "]"
    return str(json.dumps(value, allow_nan=False))
