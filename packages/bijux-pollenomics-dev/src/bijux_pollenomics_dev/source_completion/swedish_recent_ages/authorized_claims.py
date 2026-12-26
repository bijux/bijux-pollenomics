"""Reconcile scoped native age fields with their projected claim occurrences."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from copy import deepcopy
from decimal import Decimal
import math
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id
from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import digest


def same_native_value(left: object, right: object) -> bool:
    """Compare represented JSON values, retaining Boolean and field boundaries.

    A normalized float is compared by its shortest round-trippable decimal
    spelling; a native decimal with additional lost digits therefore differs.
    This does not reconstruct an unavailable original numeric token.
    """
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is bool and type(right) is bool and left is right
    if isinstance(left, (int, float, Decimal)) or isinstance(
        right, (int, float, Decimal)
    ):
        if not isinstance(left, (int, float, Decimal)) or not isinstance(
            right, (int, float, Decimal)
        ):
            return False
        if (
            isinstance(left, float)
            and not math.isfinite(left)
            or isinstance(right, float)
            and not math.isfinite(right)
        ):
            return False
        a, b = Decimal(str(left)), Decimal(str(right))
        return a.is_finite() and b.is_finite() and a == b
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(
            same_native_value(left[key], right[key]) for key in left
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            same_native_value(a, b) for a, b in zip(left, right, strict=True)
        )
    return type(left) is type(right) and left == right


def reconcile_authorized_claims(
    selected: Mapping[str, Any], claims: Sequence[Mapping[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Preserve each selected native age occurrence and its sample owner.

    The caller must obtain `selected` within the current source-use transaction;
    a dictionary or a serialized receipt is not itself an authorization.
    """
    dataset, unit, site = (
        selected.get(key) for key in ("dataset_id", "collection_unit_id", "site_id")
    )
    if any(type(value) is not int or value <= 0 for value in (dataset, unit, site)):
        raise ValueError("Authorized native owners are invalid")
    native_ages = selected.get("sample_ages")
    if not isinstance(native_ages, dict) or not native_ages:
        raise ValueError("Authorized sample roster is unavailable")
    grouped: dict[str, list[Mapping[str, Any]]] = {}
    for key, value in native_ages.items():
        if not isinstance(key, str):
            raise ValueError("Authorized sample key is invalid")
        try:
            number = positive_native_id(key, allow_decimal_text=True)
        except ValueError as error:
            raise ValueError("Authorized sample key is invalid") from error
        if (
            str(number) != key
            or not isinstance(value, dict)
            or set(value) != {"present", "value"}
            or type(value["present"]) is not bool
        ):
            raise ValueError("Authorized sample age field is invalid")
        if (
            value["present"]
            and value["value"] is not None
            and not isinstance(value["value"], list)
            or not value["present"]
            and value["value"] is not None
        ):
            raise ValueError("Authorized age presence differs from its value")
        grouped[f"neotoma:sample:{key}"] = []
    seen: set[str] = set()
    multiplicity: Counter[tuple[str, str]] = Counter()
    ordinals: dict[tuple[str, str], set[int]] = defaultdict(set)
    for claim in claims:
        sid, cid = claim.get("subject_id"), claim.get("chronology_claim_id")
        if (
            not isinstance(sid, str)
            or sid not in grouped
            or not isinstance(cid, str)
            or not cid
            or cid in seen
            or claim.get("subject_type") != "sample"
            or claim.get("site_id") != f"neotoma:site:{site}"
            or claim.get("collection_unit_id") != f"neotoma:collection-unit:{unit}"
            or claim.get("dataset_id") != f"neotoma:dataset:{dataset}"
            or not isinstance(claim.get("source_payload"), dict)
        ):
            raise ValueError("Projected claim identity or owner differs")
        payload = claim["source_payload"]
        payload_digest = digest(payload)
        key = digest(
            {
                "sample_id": sid,
                "dataset_id": claim["dataset_id"],
                "source_payload": payload,
            }
        )[:24]
        prefix = f"neotoma:age-claim:{key}:"
        suffix = cid[len(prefix) :] if cid.startswith(prefix) else ""
        if not suffix.isascii() or not suffix.isdecimal() or suffix.startswith("0"):
            raise ValueError("Projected age occurrence identity differs")
        ordinal = int(suffix)
        if (
            claim.get("source_relation_path")
            != f"{claim['dataset_id']}/{sid}/ages/{key}:{ordinal}"
        ):
            raise ValueError("Projected age occurrence identity differs")
        occurrence_key = (sid, payload_digest)
        multiplicity[occurrence_key] += 1
        ordinals[occurrence_key].add(ordinal)
        seen.add(cid)
        grouped[sid].append(claim)
    if any(
        values != set(range(1, multiplicity[key] + 1))
        for key, values in ordinals.items()
    ):
        raise ValueError("Projected age occurrence ordinals differ")
    result: dict[str, dict[str, Any]] = {}
    for sid, rows in grouped.items():
        native = native_ages[sid.removeprefix("neotoma:sample:")]
        values = (
            native["value"] if native["present"] and native["value"] is not None else []
        )
        if len(values) != len(rows):
            raise ValueError("Native and projected age occurrence counts differ")
        unused = list(rows)
        ordered = []
        for value in values:
            matches = [
                i
                for i, row in enumerate(unused)
                if same_native_value(value, row["source_payload"])
            ]
            if not matches:
                raise ValueError("Native and projected age payloads differ")
            ordered.append(deepcopy(dict(unused.pop(matches[0]))))
        result[sid] = {
            "ages_present": native["present"],
            "ages_null": native["present"] and native["value"] is None,
            "claims": ordered,
        }
    return result
