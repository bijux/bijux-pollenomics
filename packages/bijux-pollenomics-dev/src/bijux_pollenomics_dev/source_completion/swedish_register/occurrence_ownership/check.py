"""Compare source occurrences with the Swedish register without merging owners."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

KEYS = {
    "site": "site_id",
    "collection_unit": "collection_unit_id",
    "dataset": "dataset_id",
    "sample": "sample_id",
}
OWNERS = {
    "site": ("site_id",),
    "collection_unit": ("site_id", "collection_unit_id"),
    "dataset": ("site_id", "collection_unit_id", "dataset_id"),
    "sample": ("site_id", "collection_unit_id", "dataset_id", "sample_id"),
}


def _index(rows: Sequence[Mapping[str, Any]], key: str) -> dict[str, Mapping[str, Any]]:
    result: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        value = row.get(key)
        if not isinstance(value, str) or not value or value in result:
            raise ValueError(f"Missing or duplicate source occurrence: {key}")
        result[value] = row
    return result


def _lookup(
    rows: Mapping[str, Mapping[str, Any]], key: object
) -> Mapping[str, Any] | None:
    return rows.get(key) if isinstance(key, str) else None


def expected_occurrences(
    surfaces: Mapping[str, Sequence[Mapping[str, Any]]], query_site_ids: set[int]
) -> list[dict[str, Any]]:
    """Derive each input disposition and expected owner path from source rows.

    Country and source labels are preserved claims; they are not checked against
    physical geography here. A query member outside the retained frame is refused.
    """
    indexed = {kind: _index(surfaces[kind], key) for kind, key in KEYS.items()}
    sites = indexed["site"]
    native: set[int] = set()
    selected: set[str] = set()
    for site_id, row in sites.items():
        identity = row.get("source_site_id")
        if type(identity) is not int or identity <= 0 or identity in native:
            raise ValueError("Missing or duplicate native site identity")
        native.add(identity)
        labels = row.get("source_geopolitical")
        if labels is None:
            labels = []
        if not isinstance(labels, list) or any(not isinstance(x, str) for x in labels):
            raise ValueError("Unsupported native geography labels")
        if (
            row.get("country_code") == "SE"
            or identity in query_site_ids
            or any(x.strip().casefold() == "sweden" for x in labels)
        ):
            selected.add(site_id)
    if (
        any(type(value) is not int or value <= 0 for value in query_site_ids)
        or not query_site_ids <= native
    ):
        raise ValueError("Query site identities are invalid or outside source frame")

    result: list[dict[str, Any]] = []
    for kind in KEYS:
        for identity, row in indexed[kind].items():
            site = _lookup(sites, row.get("site_id"))
            if site is None:
                raise ValueError("Occurrence site owner is absent")
            if kind in {"collection_unit", "dataset", "sample"}:
                unit = _lookup(
                    indexed["collection_unit"], row.get("collection_unit_id")
                )
                if unit is None or unit.get("site_id") != row.get("site_id"):
                    raise ValueError("Occurrence collection-unit owner differs")
            if kind in {"dataset", "sample"}:
                dataset = _lookup(indexed["dataset"], row.get("dataset_id"))
                if dataset is None or any(
                    dataset.get(k) != row.get(k)
                    for k in ("site_id", "collection_unit_id")
                ):
                    raise ValueError("Occurrence dataset owner differs")
            country = site.get("country_code")
            if not isinstance(country, str) or not country:
                raise ValueError("Country classification is missing")
            if kind != "site" and row.get("country_code") != country:
                raise ValueError("Occurrence country differs from its source site")
            disposition = (
                "geography_unresolved"
                if country == "UNASSIGNED"
                else "country_assigned_sweden"
                if country == "SE"
                else "out_of_frame"
            )
            result.append(
                {
                    "entity_kind": kind,
                    "source_key": identity,
                    "owner_path": {k: row[k] for k in OWNERS[kind]},
                    "country_code": country,
                    "source_site_id": site["source_site_id"],
                    "query_member": site["source_site_id"] in query_site_ids,
                    "source_label_sweden": any(
                        label.strip().casefold() == "sweden"
                        for label in (site.get("source_geopolitical") or [])
                    ),
                    "disposition": disposition,
                    "expected_register_member": row["site_id"] in selected,
                    "output_source_key": identity
                    if row["site_id"] in selected
                    else None,
                }
            )
    return sorted(result, key=lambda x: (x["entity_kind"], x["source_key"]))


def verify_register(
    expected: Sequence[Mapping[str, Any]], records: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """Reject omitted, duplicated, substituted, or owner-swapped register rows."""
    roster = {(row["entity_kind"], row["source_key"]): row for row in expected}
    if len(roster) != len(expected):
        raise ValueError("Expected occurrence keys are duplicated")
    seen: set[tuple[str, str]] = set()
    for row in records:
        kind = row.get("entity_kind")
        if not isinstance(kind, str) or kind not in KEYS:
            raise ValueError("Unknown register entity kind")
        key = row.get(KEYS[kind])
        if not isinstance(key, str):
            raise ValueError("Register occurrence identity is invalid")
        occurrence = (kind, key)
        source = roster.get(occurrence)
        if (
            occurrence in seen
            or source is None
            or not source["expected_register_member"]
        ):
            raise ValueError("Register occurrence is duplicated or unexpected")
        if (
            type(row.get("source_site_id")) is not int
            or type(row.get("query_member")) is not bool
            or type(row.get("source_label_sweden")) is not bool
        ):
            raise ValueError("Register native identity or membership type differs")
        if any(
            row.get(field) != source[field]
            for field in (
                "country_code",
                "source_site_id",
                "query_member",
                "source_label_sweden",
            )
        ) or any(row.get(k) != v for k, v in source["owner_path"].items()):
            raise ValueError("Register occurrence owner or country differs from source")
        seen.add(occurrence)
    required = {key for key, row in roster.items() if row["expected_register_member"]}
    if seen != required:
        raise ValueError("Register occurrence membership differs from source roster")
    counts = Counter(row["disposition"] for row in expected)
    return {
        "source_occurrences": len(expected),
        "register_occurrences": len(seen),
        "dispositions": dict(sorted(counts.items())),
    }


def resolved_owner_count(
    occurrences: Sequence[str], hypotheses: Mapping[str, tuple[str, str | None]]
) -> dict[str, int]:
    """Count only explicitly resolved groups, keeping unresolved occurrences apart."""
    if len(set(occurrences)) != len(occurrences) or set(hypotheses) != set(occurrences):
        raise ValueError("Alias hypothesis must cover each distinct occurrence exactly")
    groups: set[str] = set()
    unresolved = 0
    for occurrence in occurrences:
        status, group = hypotheses[occurrence]
        if status == "resolved" and isinstance(group, str) and group:
            groups.add(group)
        elif status in {"unresolved", "contradictory"} and group is None:
            unresolved += 1
        else:
            raise ValueError("Invalid physical-owner hypothesis")
    return {
        "source_occurrences": len(occurrences),
        "resolved_independent_owners": len(groups),
        "unresolved_occurrences": unresolved,
    }
