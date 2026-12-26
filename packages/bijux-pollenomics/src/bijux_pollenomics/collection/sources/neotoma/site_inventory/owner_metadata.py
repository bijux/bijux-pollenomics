"""Reconcile source metadata at its native site, unit and dataset owners."""

from __future__ import annotations

from collections.abc import Mapping
import copy
import json
from typing import Any

from ..client import positive_native_id


def _available(value: object) -> bool:
    return value is not None and not (isinstance(value, str) and not value.strip())


def native_owner_key(value: object) -> str:
    """Canonicalize declared positive IDs using the governed legacy grammar."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return ""
    if isinstance(value, bool):
        raise ValueError("Neotoma source owner identity is invalid")
    try:
        return f"native:{positive_native_id(value, allow_decimal_text=True)}"
    except ValueError:
        # Flat inventory readers retain opaque or non-integer identity tokens.
        # Their type and representation remain distinct from native identities.
        if not isinstance(value, (str, int, float)):
            raise ValueError("Neotoma source owner identity is invalid") from None
        return f"legacy:{type(value).__name__}:{json.dumps(value, allow_nan=False)}"


def reconcile_owner_field(
    existing: dict[str, object], incoming: Mapping[str, object], field: str, owner: str
) -> None:
    """Retain complementary source values and refuse incompatible claims."""
    left, right = existing.get(field), incoming.get(field)
    if not _available(left):
        if _available(right):
            existing[field] = copy.deepcopy(right)
        return
    if not _available(right):
        return
    if field in {"collectionunitid", "datasetid"}:
        if native_owner_key(left) != native_owner_key(right):
            raise ValueError(f"Neotoma {owner} has conflicting {field} claims")
        key = native_owner_key(left)
        if key.startswith("native:"):
            existing[field] = int(key.removeprefix("native:"))
        return
    first = left.strip() if isinstance(left, str) else left
    second = right.strip() if isinstance(right, str) else right
    if json.dumps(first, sort_keys=True, allow_nan=False) != json.dumps(
        second, sort_keys=True, allow_nan=False
    ):
        raise ValueError(f"Neotoma {owner} has conflicting {field} claims")
    if isinstance(left, str) and isinstance(right, str):
        existing[field] = min(left, right)


def _doi_set(value: object) -> set[str] | None:
    if value is None:
        return None
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise ValueError("Neotoma doi claims must be lists of nonempty text")
    return {item.strip() for item in value}


def reconcile_dataset_doi(
    dataset: dict[str, Any],
    other: Mapping[str, object],
    *,
    preserve_existing: bool = False,
) -> None:
    """Compare DOI sets without changing the selected native list unnecessarily."""
    left_raw, right_raw = dataset.get("doi"), other.get("doi")
    left, right = _doi_set(left_raw), _doi_set(right_raw)
    if left is not None and right is not None and left != right:
        raise ValueError(
            f"Neotoma dataset {dataset.get('datasetid')!r} has conflicting doi claims"
        )
    if left is None and right is not None:
        dataset["doi"] = copy.deepcopy(right_raw)
    elif left is not None and right is not None and not preserve_existing:
        assert isinstance(left_raw, list) and isinstance(right_raw, list)
        dataset["doi"] = copy.deepcopy(min(left_raw, right_raw))


def validate_chronology_owners(values: object) -> None:
    """Refuse a wrapper and nested chronology with different native IDs."""
    if not isinstance(values, list):
        return
    for wrapper in values:
        if not isinstance(wrapper, dict) or not isinstance(
            wrapper.get("chronology"), dict
        ):
            continue
        outer, inner = (
            wrapper.get("chronologyid"),
            wrapper["chronology"].get("chronologyid"),
        )
        if outer is None or inner is None:
            continue
        try:
            matches = positive_native_id(outer) == positive_native_id(inner)
        except ValueError as error:
            raise ValueError(
                "Neotoma chronology wrapper has invalid identity"
            ) from error
        if not matches:
            raise ValueError(
                "Neotoma chronology wrapper conflicts with nested identity"
            )
