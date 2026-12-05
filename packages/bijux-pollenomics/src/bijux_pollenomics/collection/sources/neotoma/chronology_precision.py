"""Refuse native chronology tokens whose decoding changes supported semantics."""

from collections.abc import Iterator
from decimal import Decimal, InvalidOperation
import json
import math
from typing import Any

_MAX_SAMPLE_INTERVALS = 1_000_000
_MAX_SAMPLE_DECIMAL_CHARS = 4096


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


def _sample_intervals(payload: object) -> Iterator[tuple[object, object, object]]:
    for site in _sites(payload):
        unit = _mapping(site.get("collectionunit"))
        dataset = unit.get("dataset")
        if not isinstance(dataset, dict):
            dataset = site.get("dataset")
        for sample in _rows(_mapping(dataset).get("samples")):
            for raw in _rows(_mapping(sample).get("ages")):
                age = _mapping(raw)
                age_type = age.get("agetype")
                if not isinstance(age_type, str) or age_type.strip() not in (
                    "Calendar years BP",
                    "Calibrated radiocarbon years BP",
                ):
                    continue
                yield age.get("age"), age.get("ageyounger"), age.get("ageolder")


def _decoded_number(value: object) -> int | float | None:
    if isinstance(value, _FloatToken):
        number = float(value)
        return number if math.isfinite(number) else None
    if type(value) is int:
        try:
            return value if math.isfinite(value) else None
        except OverflowError:
            return None
    return None


def _original_number(value: object) -> Decimal:
    if isinstance(value, _FloatToken):
        if len(value) > _MAX_SAMPLE_DECIMAL_CHARS:
            raise ValueError("Neotoma sample age precision token exceeds work limit")
        if not any(digit in "123456789" for digit in value.lower().split("e", 1)[0]):
            return Decimal(0)
        try:
            return Decimal(value)
        except InvalidOperation as error:
            raise ValueError(
                "Neotoma sample age precision token is unsupported"
            ) from error
    assert type(value) is int
    return Decimal(value)


def _check_sample_interval(point: object, younger: object, older: object) -> None:
    decoded = tuple(_decoded_number(value) for value in (point, younger, older))
    decoded_point, decoded_younger, decoded_older = decoded
    if (
        decoded_younger is None
        or decoded_older is None
        or decoded_younger < 0
        or decoded_older < 0
        or decoded_younger > decoded_older
    ):
        return
    if point is not None and (
        decoded_point is None
        or decoded_point < 0
        or not decoded_younger <= decoded_point <= decoded_older
    ):
        return
    for left, right in ((0, 1), (0, 2), (1, 2)):
        if (
            decoded[left] is None
            or decoded[right] is None
            or decoded[left] != decoded[right]
        ):
            continue
        first = _original_number((point, younger, older)[left])
        second = _original_number((point, younger, older)[right])
        if (left, right) == (0, 2) and first > second:
            raise ValueError("Neotoma sample age comparison loses precision")
        if (left, right) == (0, 1) and first < second:
            raise ValueError("Neotoma sample age comparison loses precision")
        if (left, right) == (1, 2) and first != second:
            raise ValueError("Neotoma sample age comparison loses precision")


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
    sample_float_present = any(
        isinstance(value, float) for row in _sample_intervals(parsed) for value in row
    )
    if (
        any(isinstance(value, float) for value in identities)
        or any(isinstance(value, float) for pair in bounds for value in pair)
        or sample_float_present
    ):
        tokens = json.loads(
            content, parse_float=_FloatToken, parse_constant=_FloatToken
        )
        for value in _identities(tokens):
            _check(value)
        for younger, older in _age_bounds(tokens):
            _check_age_bounds(younger, older)
        if sample_float_present:
            for count, (point, younger, older) in enumerate(
                _sample_intervals(tokens), 1
            ):
                if count > _MAX_SAMPLE_INTERVALS:
                    raise ValueError("Neotoma sample age precision exceeds work limit")
                _check_sample_interval(point, younger, older)
