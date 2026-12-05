"""Refuse chronology ID tokens that change identity during float decoding."""

from decimal import Decimal, InvalidOperation
import json
import math
from typing import Any


class _FloatToken(str):
    """Retain a native JSON number's spelling for chronology identity checks."""


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _rows(value: object) -> list[Any]:
    return value if isinstance(value, list) else []


def _identities(payload: object) -> list[object]:
    obj = _mapping(payload)
    roots = _rows(obj.get("rows")) + _rows(obj.get("data"))
    if "site" in obj:
        roots.append(obj)
    result: list[object] = []
    for raw in roots:
        site = _mapping(_mapping(raw).get("site"))
        unit = _mapping(site.get("collectionunit"))
        default = unit.get("defaultchronology")
        result.append(default if default is not None else site.get("defaultchronology"))
        models = unit.get("chronologies")
        if models is None:
            models = site.get("chronologies")
        for wrapper in _rows(models):
            row = _mapping(wrapper)
            result.append(row.get("chronologyid"))
            model = _mapping(row.get("chronology"))
            result.append(model.get("chronologyid"))
            for control in _rows(model.get("chroncontrols")):
                result.append(_mapping(control).get("chroncontrolid"))
        dataset = unit.get("dataset")
        if not isinstance(dataset, dict):
            dataset = site.get("dataset")
        for sample in _rows(_mapping(dataset).get("samples")):
            for age in _rows(_mapping(sample).get("ages")):
                result.append(_mapping(age).get("chronologyid"))
    return result


def _check(value: object) -> None:
    if not isinstance(value, _FloatToken):
        return
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Neotoma chronology identity loses precision before selection")
    mantissa = value.lower().split("e", 1)[0]
    if number == 0:
        if any(digit in "123456789" for digit in mantissa):
            raise ValueError(
                "Neotoma chronology identity loses precision before selection"
            )
        return
    try:
        original = Decimal(value)
        normalized = (
            Decimal(int(number)) if number.is_integer() else Decimal(str(number))
        )
        if original != normalized:
            raise ValueError(
                "Neotoma chronology identity loses precision before selection"
            )
    except InvalidOperation as error:
        raise ValueError(
            "Neotoma chronology identity precision exponent is unsupported"
        ) from error


def check_native_chronology_tokens(content: bytes | str, parsed: object) -> None:
    """Check recognized chronology fields, even in incomplete site-shaped records."""
    if any(isinstance(value, float) for value in _identities(parsed)):
        for value in _identities(
            json.loads(content, parse_float=_FloatToken, parse_constant=_FloatToken)
        ):
            _check(value)
