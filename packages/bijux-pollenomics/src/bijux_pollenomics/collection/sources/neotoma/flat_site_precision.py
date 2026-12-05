"""Refuse changed site IDs in flat Neotoma site inventories."""

from decimal import Decimal, InvalidOperation
import json
import math
from typing import Any


class _FloatToken(str):
    """Preserve a JSON floating-point token before conversion."""


def _site_ids(payload: object) -> list[object]:
    if not isinstance(payload, dict) or not isinstance(payload.get("rows"), list):
        return []
    return [row.get("siteid") for row in payload["rows"] if isinstance(row, dict)]


def _check(value: object) -> None:
    if not isinstance(value, _FloatToken):
        return
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Neotoma flat site identity loses precision before admission")
    if number == 0:
        mantissa = value.lower().split("e", 1)[0]
        if any(digit in "123456789" for digit in mantissa):
            raise ValueError(
                "Neotoma flat site identity loses precision before admission"
            )
        return
    try:
        if Decimal(value) != Decimal(str(number)):
            raise ValueError(
                "Neotoma flat site identity loses precision before admission"
            )
    except InvalidOperation as error:
        raise ValueError(
            "Neotoma flat site identity precision exponent is unsupported"
        ) from error


def check_flat_site_tokens(content: str, parsed: object) -> None:
    """Check only flat rows consumed by the repository site materializer."""
    if any(isinstance(value, float) for value in _site_ids(parsed)):
        tokens: Any = json.loads(
            content, parse_float=_FloatToken, parse_constant=_FloatToken
        )
        for value in _site_ids(tokens):
            _check(value)
