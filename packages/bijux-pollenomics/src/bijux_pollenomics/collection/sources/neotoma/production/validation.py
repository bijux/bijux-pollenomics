from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem.regular_inputs import (
    read_regular_file as read_bounded_regular_file,
)

SOURCE_MAX_BYTES = 512 * 1024 * 1024


def _unique_json_members(items: list[tuple[str, Any]]) -> dict[str, Any]:
    """Refuse ambiguous archive objects before selecting source identities."""
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"Neotoma JSON contains a duplicate member: {key[:80]!r}")
        result[key] = value
    return result


class _AgeFloatToken(str):
    """Preserve number spelling while checking sample-age underflow."""


def _sample_age_values(payload: object) -> Iterator[object]:
    if not isinstance(payload, dict):
        return
    roots = [
        item
        for key in ("rows", "data")
        if isinstance(items := payload.get(key), list)
        for item in items
    ]
    if "site" in payload:
        roots.append(payload)
    for raw in roots:
        site = raw.get("site") if isinstance(raw, dict) else None
        if not isinstance(site, dict):
            continue
        unit = site.get("collectionunit")
        dataset = unit.get("dataset") if isinstance(unit, dict) else None
        if not isinstance(dataset, dict):
            dataset = site.get("dataset")
        samples = dataset.get("samples") if isinstance(dataset, dict) else None
        if not isinstance(samples, list):
            continue
        for sample in samples:
            ages = sample.get("ages") if isinstance(sample, dict) else None
            if not isinstance(ages, list):
                continue
            for age in ages:
                if isinstance(age, dict):
                    for field in ("age", "ageyounger", "ageolder"):
                        yield age.get(field)


def _refuse_underflowing_sample_age_tokens(content: bytes, parsed: object) -> None:
    if not any(
        isinstance(value, float) and value == 0.0
        for value in _sample_age_values(parsed)
    ):
        return
    tokenized = json.loads(content, parse_float=_AgeFloatToken)
    for value in _sample_age_values(tokenized):
        if isinstance(value, _AgeFloatToken) and float(value) == 0.0:
            mantissa = value.lower().split("e", 1)[0]
            if any(digit in "123456789" for digit in mantissa):
                raise ValueError("Neotoma sample age token underflows to zero")


def validated_input_directory(path: Path, label: str) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        raise ValueError(f"{label} path must be absolute")
    if candidate.is_symlink() or not candidate.is_dir():
        raise ValueError(f"{label} must be a non-symlink directory: {candidate}")
    return candidate.resolve(strict=True)


def validated_output_target(
    output_root: Path,
    approved_parent: Path,
    *,
    validate_directory: Any = validated_input_directory,
) -> Path:
    output = Path(output_root)
    parent = Path(approved_parent)
    if not output.is_absolute() or not parent.is_absolute():
        raise ValueError("Output and approved output parent must be absolute")
    resolved_parent = validate_directory(parent, "approved output parent")
    if output.exists() and output.is_symlink():
        raise ValueError("Neotoma production output must not be a symlink")
    resolved_output_parent = output.parent.resolve(strict=True)
    resolved_output = (resolved_output_parent / output.name).resolve(strict=False)
    if resolved_output == resolved_parent or not resolved_output.is_relative_to(
        resolved_parent
    ):
        raise ValueError("Neotoma production output is outside its approved parent")
    return resolved_output


def read_regular_file(path: Path) -> bytes:
    return read_bounded_regular_file(path, max_bytes=SOURCE_MAX_BYTES)


def json_object(
    content: bytes, path: Path, *, json_module: Any = json
) -> dict[str, object]:
    try:
        payload = json_module.loads(content, object_pairs_hook=_unique_json_members)
    except (UnicodeDecodeError, json_module.JSONDecodeError) as error:
        raise ValueError(f"Invalid JSON input: {path}") from error
    if not isinstance(payload, dict):
        raise ValueError(f"JSON input must be an object: {path}")
    from ..chronology_precision import check_native_chronology_tokens
    from ..count_precision import check_native_count_tokens
    from ..dataset_precision import check_native_dataset_tokens
    from ..sample_precision import check_native_sample_tokens
    from ..site_unit_precision import check_native_site_unit_tokens
    from ..taxon_precision import check_native_taxon_tokens

    check_native_count_tokens(content, payload)
    check_native_dataset_tokens(content, payload)
    check_native_sample_tokens(content, payload)
    check_native_site_unit_tokens(content, payload)
    check_native_taxon_tokens(content, payload)
    check_native_chronology_tokens(content, payload)
    _refuse_underflowing_sample_age_tokens(content, payload)
    return payload


def mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} must be an object")
    return value


def integer(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer")
    return value


def positive_integer(
    value: object,
    label: str,
    *,
    parse_integer: Callable[[object, str], int] = integer,
) -> int:
    result = parse_integer(value, label)
    if result < 1:
        raise ValueError(f"{label} must be positive")
    return result


def non_negative_integer(
    value: object,
    label: str,
    *,
    parse_integer: Callable[[object, str], int] = integer,
) -> int:
    result = parse_integer(value, label)
    if result < 0:
        raise ValueError(f"{label} must be non-negative")
    return result


def integer_list(
    value: object,
    label: str,
    *,
    parse_integer: Callable[[object, str], int] = integer,
) -> list[int]:
    if not isinstance(value, list):
        raise ValueError(f"{label} must be a list")
    return [parse_integer(item, label) for item in value]


def expect_equal(actual: object, expected: object, label: str) -> None:
    if actual != expected or (
        type(expected) in (int, bool) and type(actual) is not type(expected)
    ):
        raise ValueError(f"{label} mismatch: expected {expected!r}, got {actual!r}")


def canonical_digest(
    payload: object, *, json_module: Any = json, hashlib_module: Any = hashlib
) -> str:
    content = json_module.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return str(hashlib_module.sha256(content).hexdigest())
