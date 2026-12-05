"""Refuse native chronology tokens whose decoding changes supported semantics."""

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


def _sites(payload: object) -> list[dict[str, Any]]:
    obj = _mapping(payload)
    roots = _rows(obj.get("rows")) + _rows(obj.get("data"))
    if "site" in obj:
        roots.append(obj)
    return [_mapping(_mapping(raw).get("site")) for raw in roots]


def _models(site: dict[str, Any]) -> list[Any]:
    unit = _mapping(site.get("collectionunit"))
    models = unit.get("chronologies")
    return _rows(site.get("chronologies") if models is None else models)


def _identities(payload: object) -> list[object]:
    result: list[object] = []
    for site in _sites(payload):
        unit = _mapping(site.get("collectionunit"))
        default = unit.get("defaultchronology")
        result.append(default if default is not None else site.get("defaultchronology"))
        for wrapper in _models(site):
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


def _age_bounds(payload: object) -> list[tuple[object, object]]:
    result: list[tuple[object, object]] = []
    for site in _sites(payload):
        for wrapper in _models(site):
            model = _mapping(_mapping(wrapper).get("chronology"))
            metadata = _mapping(model.get("chronology"))
            bounds = _mapping(metadata.get("agerange"))
            result.append((bounds.get("ageboundyounger"), bounds.get("ageboundolder")))
    return result


def _bound_number(value: object) -> tuple[Decimal, int | float] | None:
    if isinstance(value, _FloatToken):
        number = float(value)
        if not math.isfinite(number):
            return None
        if number == 0:
            mantissa = value.lower().split("e", 1)[0]
            if any(digit in "123456789" for digit in mantissa):
                raise ValueError("Neotoma age bound loses precision before admission")
            return Decimal(0), number
        try:
            return Decimal(value), number
        except InvalidOperation as error:
            raise ValueError(
                "Neotoma age bound precision exponent is unsupported"
            ) from error
    if type(value) is int:
        try:
            if math.isfinite(value):
                return Decimal(value), value
        except OverflowError:
            return None
    return None


def _check_age_bounds(younger: object, older: object) -> None:
    lower = _bound_number(younger)
    upper = _bound_number(older)
    if (
        lower is not None
        and upper is not None
        and (
            (lower[0] != upper[0] and lower[1] == upper[1])
            or (lower[0] > upper[0] and lower[1] < upper[1])
        )
    ):
        raise ValueError("Neotoma age bound precision is lost before admission")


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
    """Check recognized identities and age bounds, including incomplete site records."""
    identities = _identities(parsed)
    bounds = _age_bounds(parsed)
    if any(isinstance(value, float) for value in identities) or any(
        isinstance(value, float) for pair in bounds for value in pair
    ):
        tokens = json.loads(
            content, parse_float=_FloatToken, parse_constant=_FloatToken
        )
        for value in _identities(tokens):
            _check(value)
        for younger, older in _age_bounds(tokens):
            _check_age_bounds(younger, older)
