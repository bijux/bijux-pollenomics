"""Refuse changed taxon IDs in nested collection-unit sample datum rows."""

from decimal import Decimal, InvalidOperation
import json
import math
from typing import Any


class _FloatToken(str):
    """Preserve the source spelling of a JSON floating-point token."""


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _rows(value: object) -> list[Any]:
    return value if isinstance(value, list) else []


def _taxon_ids(payload: object) -> list[object]:
    obj = _mapping(payload)
    roots = _rows(obj.get("rows")) + _rows(obj.get("data"))
    if "site" in obj:
        roots.append(obj)
    values: list[object] = []
    for root in roots:
        site = _mapping(_mapping(root).get("site"))
        unit = _mapping(site.get("collectionunit"))
        dataset = _mapping(unit.get("dataset"))
        for sample in _rows(dataset.get("samples")):
            for datum in _rows(_mapping(sample).get("datum")):
                values.append(_mapping(datum).get("taxonid"))
    return values


def _check(value: object) -> None:
    if not isinstance(value, _FloatToken):
        return
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Neotoma taxon identity loses precision before admission")
    if number == 0:
        mantissa = value.lower().split("e", 1)[0]
        if any(digit in "123456789" for digit in mantissa):
            raise ValueError("Neotoma taxon identity loses precision before admission")
        return
    try:
        normalized = (
            Decimal(int(number)) if number.is_integer() else Decimal(str(number))
        )
        if Decimal(value) != normalized:
            raise ValueError("Neotoma taxon identity loses precision before admission")
    except InvalidOperation as error:
        raise ValueError(
            "Neotoma taxon identity precision exponent is unsupported"
        ) from error


def check_native_taxon_tokens(content: bytes | str, parsed: object) -> None:
    """Check raw taxon ID spellings in nested collection-unit download rows."""
    if any(isinstance(value, float) for value in _taxon_ids(parsed)):
        tokens = json.loads(
            content, parse_float=_FloatToken, parse_constant=_FloatToken
        )
        for value in _taxon_ids(tokens):
            _check(value)
