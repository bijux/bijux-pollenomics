"""Decode native SEAD JSON without losing source-member identity."""

from __future__ import annotations

import json
import math
from typing import Any


class SeadSourceJsonError(ValueError):
    """The native SEAD response cannot be decoded unambiguously."""


def _unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise SeadSourceJsonError("SEAD source JSON repeats an object key")
        result[key] = value
    return result


def _nonfinite(_value: str) -> None:
    raise SeadSourceJsonError("SEAD source JSON contains a nonfinite number")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise SeadSourceJsonError("SEAD source JSON contains a nonfinite number")
    return number


def decode_sead_json(raw: str | bytes) -> object:
    """Keep ordinary finite JSON values and reject ambiguous members at any depth."""
    try:
        return json.loads(
            raw,
            object_pairs_hook=_unique,
            parse_constant=_nonfinite,
            parse_float=_finite_float,
        )
    except SeadSourceJsonError:
        raise
    except (UnicodeDecodeError, ValueError, RecursionError) as error:
        raise SeadSourceJsonError("SEAD source JSON is malformed") from error


def validate_sead_json_value(value: object) -> None:
    """Require finite JSON serializability for an already-decoded source.

    A decoded object cannot prove that its original bytes had unique members.
    """
    try:
        json.dumps(value, allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError) as error:
        raise SeadSourceJsonError(
            "SEAD source value cannot be serialized as finite JSON"
        ) from error
