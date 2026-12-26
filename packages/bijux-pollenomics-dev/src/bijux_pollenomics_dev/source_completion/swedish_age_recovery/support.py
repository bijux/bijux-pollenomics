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
