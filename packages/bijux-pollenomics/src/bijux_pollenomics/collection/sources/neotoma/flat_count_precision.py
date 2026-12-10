"""Refuse flat inventory count tokens that cannot survive integer projection."""

from decimal import Decimal, InvalidOperation
import json
import math
from typing import Any


class _FloatToken(str):
    """Retain a JSON float spelling until the count consumer has checked it."""


def _counts(payload: object) -> list[object]:
    if not isinstance(payload, dict) or not isinstance(payload.get("rows"), list):
        return []
    return [
        row.get(field)
        for row in payload["rows"]
        if isinstance(row, dict)
        for field in (
            "dataset_count",
            "sample_count",
            "chronology_count",
            "taxon_count",
        )
    ]


def check_flat_count_tokens(content: str, parsed: object) -> None:
    """Check numeric counts at the flat materializer's source-byte boundary."""
    if not any(isinstance(value, float) for value in _counts(parsed)):
        return
    tokens: Any = json.loads(
        content, parse_float=_FloatToken, parse_constant=_FloatToken
    )
    for value in _counts(tokens):
        if not isinstance(value, _FloatToken):
            continue
        number = float(value)
        if not math.isfinite(number) or not number.is_integer():
            raise ValueError("Neotoma flat count is not an exact integer")
        try:
            if Decimal(value) != Decimal(int(number)):
                raise ValueError("Neotoma flat count loses precision before admission")
        except InvalidOperation as error:
            raise ValueError(
                "Neotoma flat count has an unsupported exponent"
            ) from error
