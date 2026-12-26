"""Reconcile Swedish sample support with detached, authorized native metadata."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.evidence.source_use.materialization import InternalResult

from ..swedish_recent_ages.authorized_support import reconcile_authorized_support


def reconcile_recovery_support(
    evidence: NeotomaEvidence, metadata: Mapping[int, InternalResult]
) -> dict[str, str | None]:
    """Verify full assigned-source sample support before returning licensed names.

    The results must be obtained from the current source-use transaction. This
    comparison does not authenticate a serialized result or grant a source use.
    """
    evidence.assert_unchanged()
    snapshot = evidence.manifest()["source_snapshot_id"]
    if not isinstance(snapshot, str) or not snapshot.startswith("sha256:"):
        raise ValueError("Recovery source snapshot is invalid")
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for source in evidence.rows("samples"):
        row = source.payload()
        if row.get("country_code") == "SE":
            dataset = row.get("dataset_id")
            if not isinstance(dataset, str):
                raise ValueError("Recovery sample dataset is invalid")
            groups[dataset].append(row)
    if not groups or any(type(key) is not int or key <= 0 for key in metadata):
        raise ValueError("Recovery metadata roster is invalid")
    if set(groups) != {f"neotoma:dataset:{key}" for key in metadata}:
        raise ValueError("Recovery metadata dataset roster differs")
    names: dict[str, set[str | None]] = defaultdict(set)
    for dataset, result in metadata.items():
        if not isinstance(result, InternalResult):
            raise ValueError(
                "Recovery metadata must come from a source-use transaction"
            )
        plan = result.plan
        if (
            plan.data_classes != ("metadata",)
            or plan.purpose != "swedish-count-balance"
            or len(plan.sources) != 1
            or plan.sources[0].native_key != f"neotoma:dataset:{dataset}"
            or plan.sources[0].source_revision_sha256
            != snapshot.removeprefix("sha256:")
        ):
            raise ValueError("Recovery metadata source scope differs")
        value = result.value
        if not isinstance(value, dict) or value.get("dataset_id") != dataset:
            raise ValueError("Recovery metadata owner differs")
        support = value.get("samples")
        if not isinstance(support, dict):
            raise ValueError("Recovery metadata sample support is missing")
        projection = {
            **{
                key: value.get(key)
                for key in ("dataset_id", "site_id", "collection_unit_id")
            },
            "sample_support": {
                key: {
                    field: fields[field]
                    for field in ("depth", "thickness", "analysisunitid")
                }
                for key, fields in support.items()
            },
        }
        reconcile_authorized_support(
            projection, groups[f"neotoma:dataset:{dataset}"], None
        )
        site = f"neotoma:site:{value['site_id']}"
        name_field = value.get("site_name")
        if name_field is None:
            name = None
        else:
            if (
                not isinstance(name_field, dict)
                or set(name_field) != {"present", "value"}
                or type(name_field["present"]) is not bool
                or (not name_field["present"] and name_field["value"] is not None)
                or (
                    name_field["value"] is not None
                    and not isinstance(name_field["value"], str)
                )
            ):
                raise ValueError("Recovery site name projection is invalid")
            name = name_field["value"]
        names[site].add(name)
    evidence.assert_unchanged()
    return {
        key: next(iter(values)) if len(values) == 1 else None
        for key, values in names.items()
    }


def attach_age_presence(
    assigned_screen: tuple[dict[str, Any], ...],
    recovery_samples: tuple[dict[str, Any], ...],
    unit_evidence: tuple[dict[str, Any], ...],
    presence: Mapping[str, dict[str, Any]],
) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, Any], ...]]:
    """Bind authorized native age-field states to exact sample and unit owners.

    Reconciled absence describes only this source snapshot; it neither discovers
    external depth tables nor establishes that an age or chronology is valid.
    """
    assigned = {row["sample_id"]: row for row in assigned_screen}
    if len(assigned) != len(assigned_screen) or assigned.keys() != presence.keys():
        raise ValueError("Native age presence differs from assigned sample roster")
    by_unit: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unit_sites: dict[str, str] = {}
    enriched: dict[str, dict[str, Any]] = {}
    for sample_id, row in assigned.items():
        native = presence[sample_id]
        if any(
            native.get(key) != row.get(key)
            for key in ("dataset_id", "collection_unit_id", "site_id")
        ):
            raise ValueError("Native age presence owner differs from screen")
        present, null = native.get("ages_present"), native.get("ages_null")
        native_count = native.get("native_age_occurrences")
        normalized = native.get("normalized_age_occurrences")
        typed = native.get("typed_or_numeric_age_occurrences")
        null_records = native.get("null_valued_age_occurrences")
        if (
            type(present) is not bool
            or type(null) is not bool
            or null
            and not present
            or type(native_count) is not int
            or native_count < 0
            or type(normalized) is not int
            or normalized != native_count
            or type(typed) is not int
            or not 0 <= typed <= native_count
            or type(null_records) is not int
            or not 0 <= null_records <= native_count - typed
            or native.get("native_correspondence_verified") is not True
            or (not present or null)
            and native_count != 0
        ):
            raise ValueError("Native age presence is not reconciled")
        status = (
            "omitted"
            if not present
            else "null"
            if null
            else "empty_array"
            if native_count == 0
            else "records_present"
        )
        diagnostic = {
            "native_age_field_status": status,
            "native_age_occurrences": native_count,
            "normalized_age_occurrences": normalized,
            "typed_or_numeric_age_occurrences": typed,
            "null_valued_age_occurrences": null_records,
            "native_age_correspondence": "verified_no_occurrence_loss",
        }
        enriched[sample_id] = diagnostic
        unit, site = row["collection_unit_id"], row["site_id"]
        if unit in unit_sites and unit_sites[unit] != site:
            raise ValueError("Native age presence unit has conflicting site owners")
        unit_sites[unit] = site
        by_unit[unit].append(diagnostic)
    samples = []
    seen: set[str] = set()
    for row in recovery_samples:
        sample_id = row["sample_id"]
        if sample_id in seen or sample_id not in assigned:
            raise ValueError(
                "Recovery sample is absent or duplicated in the assigned roster"
            )
        if any(
            row.get(key) != assigned[sample_id].get(key)
            for key in ("dataset_id", "collection_unit_id", "site_id")
        ):
            raise ValueError("Recovery sample owner differs from screen")
        seen.add(sample_id)
        samples.append({**row, **enriched[sample_id]})
    units = []
    observed_units: set[str] = set()
    for row in unit_evidence:
        unit = row["collection_unit_id"]
        if unit in observed_units or unit not in by_unit:
            raise ValueError("Native age presence unit roster differs")
        if row.get("site_id") != unit_sites[unit]:
            raise ValueError("Native age presence unit site owner differs")
        observed_units.add(unit)
        states = by_unit[unit]
        if row["sample_count"] != len(states):
            raise ValueError("Native age presence unit sample count differs")
        units.append(
            {
                **row,
                **{
                    f"native_age_{status}_samples": sum(
                        item["native_age_field_status"] == status for item in states
                    )
                    for status in ("omitted", "null", "empty_array", "records_present")
                },
                "native_age_occurrences": sum(
                    item["native_age_occurrences"] for item in states
                ),
                "normalized_age_occurrences": sum(
                    item["normalized_age_occurrences"] for item in states
                ),
                "typed_or_numeric_age_occurrences": sum(
                    item["typed_or_numeric_age_occurrences"] for item in states
                ),
                "null_valued_age_occurrences": sum(
                    item["null_valued_age_occurrences"] for item in states
                ),
                "native_age_correspondence": "verified_no_occurrence_loss",
            }
        )
    if observed_units != by_unit.keys():
        raise ValueError("Native age presence unit roster differs")
    return tuple(samples), tuple(units)
