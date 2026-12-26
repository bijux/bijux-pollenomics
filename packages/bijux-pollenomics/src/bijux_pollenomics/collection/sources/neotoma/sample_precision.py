"""Refuse changed IDs in native dataset sample rows."""

from decimal import Decimal, InvalidOperation
import json
import math
from typing import Any

from .source_ownership.native_dataset import native_dataset


class _FloatToken(str):
    """Preserve the source spelling of a JSON floating-point token."""


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _rows(value: object) -> list[Any]:
    return value if isinstance(value, list) else []


def _sample_ids(payload: object) -> list[object]:
    obj = _mapping(payload)
    roots = _rows(obj.get("rows")) + _rows(obj.get("data"))
    if "site" in obj:
        roots.append(obj)
    values: list[object] = []
    for root in roots:
        site = _mapping(_mapping(root).get("site"))
        dataset = _mapping(native_dataset(site))
        for sample in _rows(dataset.get("samples")):
            values.append(_mapping(sample).get("sampleid"))
    return values


def _check(value: object) -> None:
    if not isinstance(value, _FloatToken):
        return
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Neotoma sample identity loses precision before admission")
    if number == 0:
        mantissa = value.lower().split("e", 1)[0]
        if any(digit in "123456789" for digit in mantissa):
            raise ValueError("Neotoma sample identity loses precision before admission")
        return
    try:
        normalized = (
            Decimal(int(number)) if number.is_integer() else Decimal(str(number))
        )
        if Decimal(value) != normalized:
            raise ValueError("Neotoma sample identity loses precision before admission")
    except InvalidOperation as error:
        raise ValueError(
            "Neotoma sample identity precision exponent is unsupported"
        ) from error


def check_native_sample_tokens(content: bytes | str, parsed: object) -> None:
    """Check source IDs in nested collection-unit samples before projection."""
    if any(isinstance(value, float) for value in _sample_ids(parsed)):
        tokens = json.loads(
            content, parse_float=_FloatToken, parse_constant=_FloatToken
        )
        for value in _sample_ids(tokens):
            _check(value)
