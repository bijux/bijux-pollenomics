"""Refuse decoded native dataset identities that lose their source value."""

from decimal import Decimal, InvalidOperation
import json
import math
from typing import Any


class _FloatToken(str):
    """Preserve a native floating-point token before binary64 conversion."""


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _rows(value: object) -> list[Any]:
    return value if isinstance(value, list) else []


def _dataset_ids(payload: object) -> list[object]:
    obj = _mapping(payload)
    roots = _rows(obj.get("rows")) + _rows(obj.get("data"))
    if "site" in obj:
        roots.append(obj)
    identities = []
    for root in roots:
        site = _mapping(_mapping(root).get("site"))
        unit = _mapping(site.get("collectionunit"))
        identities.append(_mapping(unit.get("dataset")).get("datasetid"))
    return identities


def _check(value: object) -> None:
    if not isinstance(value, _FloatToken):
        return
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Neotoma dataset identity loses precision before admission")
    if number == 0:
        mantissa = value.lower().split("e", 1)[0]
        if any(digit in "123456789" for digit in mantissa):
            raise ValueError(
                "Neotoma dataset identity loses precision before admission"
            )
        return
    try:
        normalized = (
            Decimal(int(number)) if number.is_integer() else Decimal(str(number))
        )
        if Decimal(value) != normalized:
            raise ValueError(
                "Neotoma dataset identity loses precision before admission"
            )
    except InvalidOperation as error:
        raise ValueError(
            "Neotoma dataset identity precision exponent is unsupported"
        ) from error


def check_native_dataset_tokens(content: bytes | str, parsed: object) -> None:
    """Check the native dataset owner path without interpreting opaque metadata."""
    if any(isinstance(value, float) for value in _dataset_ids(parsed)):
        tokens = json.loads(
            content, parse_float=_FloatToken, parse_constant=_FloatToken
        )
        for value in _dataset_ids(tokens):
            _check(value)
