"""Declare source dataset occurrences before reading protected source fields."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Any


@dataclass(frozen=True)
class DatasetOccurrence:
    """A declared native dataset; source-use and geography remain unassessed."""

    dataset_id: int
    capture_status: str


@dataclass(frozen=True)
class SourceFrame:
    """A finite manifest roster, not evidence that an archive is complete."""

    manifest_sha256: str
    occurrences: tuple[DatasetOccurrence, ...]


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate source manifest key")
        result[key] = value
    return result


def _ids(value: object) -> list[int]:
    if (
        not isinstance(value, list)
        or any(type(item) is not int or item <= 0 for item in value)
        or len(set(value)) != len(value)
    ):
        raise ValueError("Source dataset roster is invalid or duplicated")
    return value


def declare_source_frame(raw: bytes, trusted_manifest_sha256: str) -> SourceFrame:
    """Bind requested datasets and available captures to exact manifest bytes.

    This operation reads only the supplied manifest, never dataset payloads. Its
    externally established digest identifies bytes; it does not authorize use or
    authenticate original acquisition. Missing downloads remain declared entries.
    """
    if (
        not isinstance(raw, bytes)
        or not isinstance(trusted_manifest_sha256, str)
        or re.fullmatch(r"[0-9a-f]{64}", trusted_manifest_sha256) is None
        or sha256(raw).hexdigest() != trusted_manifest_sha256
    ):
        raise ValueError("Source manifest differs from its trusted identity")
    try:
        value = json.loads(
            raw,
            object_pairs_hook=_unique_object,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("Nonfinite JSON")
            ),
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Source manifest is invalid JSON") from error
    if (
        not isinstance(value, dict)
        or value.get("source") != "Neotoma"
        or value.get("datasettype") != "pollen"
    ):
        raise ValueError("Source manifest family differs")
    requested = _ids(value.get("requested_dataset_ids"))
    downloaded = _ids(value.get("downloaded_dataset_ids"))
    if (
        not requested
        or not set(downloaded) <= set(requested)
        or type(value.get("requested_dataset_count")) is not int
        or value["requested_dataset_count"] != len(requested)
        or type(value.get("downloaded_dataset_count")) is not int
        or value["downloaded_dataset_count"] != len(downloaded)
        or type(value.get("row_count")) is not int
        or value["row_count"] != len(downloaded)
    ):
        raise ValueError("Source manifest counts or membership differ")
    parts = value.get("parts")
    if (
        not isinstance(parts, list)
        or type(value.get("part_count")) is not int
        or value["part_count"] != len(parts)
    ):
        raise ValueError("Source manifest parts differ")
    part_ids: list[int] = []
    for index, part in enumerate(parts, 1):
        if not isinstance(part, dict):
            raise ValueError("Source manifest part is invalid")
        members = _ids(part.get("downloaded_dataset_ids"))
        if (
            type(part.get("part_number")) is not int
            or part["part_number"] != index
            or part.get("filename") != f"part-{index:03d}.json"
            or type(part.get("downloaded_dataset_count")) is not int
            or part["downloaded_dataset_count"] != len(members)
            or type(part.get("row_count")) is not int
            or part["row_count"] != len(members)
        ):
            raise ValueError("Source manifest part membership differs")
        part_ids.extend(members)
    if len(part_ids) != len(set(part_ids)) or set(part_ids) != set(downloaded):
        raise ValueError("Source manifest part roster is incomplete or duplicated")
    captured = set(downloaded)
    return SourceFrame(
        trusted_manifest_sha256,
        tuple(
            DatasetOccurrence(
                identity, "captured" if identity in captured else "unavailable"
            )
            for identity in requested
        ),
    )
