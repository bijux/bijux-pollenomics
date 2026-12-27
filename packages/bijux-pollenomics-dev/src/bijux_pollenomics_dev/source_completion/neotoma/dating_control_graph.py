"""Account for native dating-control occurrences without inferring independence."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from decimal import Decimal
import json
from typing import Any, TypeGuard


def _positive(value: object) -> TypeGuard[int]:
    """Distinguish native integer identities from booleans and numeric aliases."""
    return type(value) is int and value > 0


def _json_value(value: Any) -> Any:
    """Retain exact source decimals, field presence and list multiplicity."""
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("A native control contains a nonfinite decimal")
        return {"kind": "decimal", "value": str(value)}
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("A native control has a nontext field name")
        return {
            "kind": "object",
            "fields": {key: _json_value(item) for key, item in value.items()},
        }
    if isinstance(value, list):
        return {"kind": "array", "items": [_json_value(item) for item in value]}
    if value is None or isinstance(value, (str, bool, int)):
        return value
    raise ValueError("A native control has an unsupported source value")


def _field(value: Mapping[str, Any], key: str) -> dict[str, Any]:
    return {"present": key in value, "value": _json_value(value.get(key))}


def _canonical(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def build_occurrence_graph(
    inventory: Mapping[int, Mapping[str, Any]],
) -> dict[str, Any]:
    """Retain each model/control occurrence and qualify shared native assay IDs.

    The caller must supply detached chronology projections from the active
    source-use transaction. This pure transformation is not an authority or a
    proof of independent samples, model validity, or scientific chronology.
    """
    datasets: list[dict[str, Any]] = []
    models: list[dict[str, Any]] = []
    controls: list[dict[str, Any]] = []
    assay_occurrences: dict[int, list[dict[str, Any]]] = defaultdict(list)
    laboratory_occurrences: dict[str, list[dict[str, Any]]] = defaultdict(list)
    source_comparisons: dict[str, tuple[str, str]] = {}
    unit_sites: dict[int, int] = {}
    if any(not _positive(identity) for identity in inventory):
        raise ValueError("A native dataset owner is invalid")
    for dataset_id, source in sorted(inventory.items()):
        if not _positive(dataset_id) or not isinstance(source, Mapping):
            raise ValueError("A native dataset owner is invalid")
        if (
            not _positive(source.get("dataset_id"))
            or source.get("dataset_id") != dataset_id
            or not _positive(source.get("site_id"))
            or not _positive(source.get("collection_unit_id"))
        ):
            raise ValueError("A chronology projection has a different native owner")
        site_id, unit_id = source["site_id"], source["collection_unit_id"]
        if unit_id in unit_sites and unit_sites[unit_id] != site_id:
            raise ValueError("A native collection unit has conflicting site owners")
        unit_sites[unit_id] = site_id
        field = source.get("chronologies")
        if not isinstance(field, Mapping) or set(field) != {"present", "value"}:
            raise ValueError("Chronology projection lacks its source field state")
        if type(field["present"]) is not bool or (
            not field["present"] and field["value"] is not None
        ):
            raise ValueError("Chronology projection field state is inconsistent")
        wrappers = field["value"]
        container_status = (
            "omitted"
            if not field["present"]
            else "null"
            if wrappers is None
            else "invalid"
            if not isinstance(wrappers, list)
            else "empty"
            if not wrappers
            else "reported"
        )
        datasets.append(
            {
                "dataset_id": dataset_id,
                "site_id": site_id,
                "collection_unit_id": unit_id,
                "chronology_field_status": container_status,
                "model_occurrences": len(wrappers) if isinstance(wrappers, list) else 0,
            }
        )
        model_id_counts: Counter[int] = Counter()
        for wrapper in wrappers if isinstance(wrappers, list) else []:
            record = wrapper.get("chronology") if isinstance(wrapper, Mapping) else None
            native_model = (
                record.get("chronologyid") if isinstance(record, Mapping) else None
            )
            if _positive(native_model):
                model_id_counts[native_model] += 1
        for model_ordinal, wrapper in enumerate(
            wrappers if isinstance(wrappers, list) else []
        ):
            raw = wrapper.get("chronology") if isinstance(wrapper, Mapping) else None
            record = raw if isinstance(raw, Mapping) else {}
            native_model = record.get("chronologyid")
            model_id = native_model if _positive(native_model) else None
            model_identity_status = (
                "unresolved"
                if model_id is None
                else "repeated_within_dataset"
                if model_id_counts[model_id] > 1
                else "reported"
            )
            model_key = f"dataset:{dataset_id}/model-occurrence:{model_ordinal}"
            raw_controls = record.get("chroncontrols")
            controls_status = (
                "model_unavailable"
                if not isinstance(raw, Mapping)
                else "omitted"
                if "chroncontrols" not in record
                else "null"
                if raw_controls is None
                else "invalid"
                if not isinstance(raw_controls, list)
                else "empty"
                if not raw_controls
                else "reported"
            )
            models.append(
                {
                    "model_occurrence": model_key,
                    "dataset_id": dataset_id,
                    "site_id": site_id,
                    "collection_unit_id": unit_id,
                    "model_ordinal": model_ordinal,
                    "native_model_id": model_id,
                    "model_identity_status": model_identity_status,
                    "native_model_id_field": _field(record, "chronologyid"),
                    "control_field_status": controls_status,
                    "control_occurrences": len(raw_controls)
                    if isinstance(raw_controls, list)
                    else 0,
                }
            )
            control_id_counts: Counter[int] = Counter()
            for item in raw_controls if isinstance(raw_controls, list) else []:
                identity = (
                    item.get("chroncontrolid") if isinstance(item, Mapping) else None
                )
                if _positive(identity):
                    control_id_counts[identity] += 1
            for control_ordinal, item in enumerate(
                raw_controls if isinstance(raw_controls, list) else []
            ):
                native = item if isinstance(item, Mapping) else {}
                raw_geo = native.get("geochron")
                geo = raw_geo if isinstance(raw_geo, Mapping) else {}
                raw_assay = geo.get("geochronid")
                assay_id = raw_assay if _positive(raw_assay) else None
                control_id = native.get("chroncontrolid")
                control_identity_status = (
                    "unresolved"
                    if not _positive(control_id)
                    else "repeated_within_model"
                    if control_id_counts[control_id] > 1
                    else "reported"
                )
                row = {
                    "control_occurrence": f"{model_key}/control-occurrence:{control_ordinal}",
                    "model_occurrence": model_key,
                    "dataset_id": dataset_id,
                    "site_id": site_id,
                    "collection_unit_id": unit_id,
                    "native_model_id": model_id,
                    "model_identity_status": model_identity_status,
                    "control_ordinal": control_ordinal,
                    "native_control_id_field": _field(native, "chroncontrolid"),
                    "control_identity_status": control_identity_status,
                    "native_assay_id_field": _field(geo, "geochronid"),
                    "source_control": _json_value(item),
                    "source_control_status": "reported"
                    if isinstance(item, Mapping)
                    else "invalid",
                    "geochron_status": "omitted"
                    if "geochron" not in native
                    else "null"
                    if raw_geo is None
                    else "reported"
                    if isinstance(raw_geo, Mapping)
                    else "invalid",
                }
                controls.append(row)
                source_comparisons[row["control_occurrence"]] = (
                    _canonical(_json_value(raw_geo)),
                    _canonical(_field(native, "depth")),
                )
                if assay_id is not None:
                    assay_occurrences[assay_id].append(row)
                lab = geo.get("labnumber")
                if isinstance(lab, str) and lab and lab == lab.strip():
                    laboratory_occurrences[lab].append(row)
    links: list[dict[str, Any]] = []
    for assay_id, rows in sorted(assay_occurrences.items()):
        model_counts = Counter(row["model_occurrence"] for row in rows)
        model_scopes = {
            (row["collection_unit_id"], row["native_model_id"])
            for row in rows
            if row["native_model_id"] is not None
        }
        native_geo: set[str] = set()
        native_depth: set[str] = set()
        for row in rows:
            encoded_geo, encoded_depth = source_comparisons[row["control_occurrence"]]
            native_geo.add(encoded_geo)
            native_depth.add(encoded_depth)
        reasons = []
        if any(count > 1 for count in model_counts.values()):
            reasons.append("repeated_assay_identifier_within_model")
        if len(native_geo) > 1 or len(native_depth) > 1:
            reasons.append("source_assay_payload_or_depth_conflict")
        if any(row["native_model_id"] is None for row in rows):
            reasons.append("unresolved_model_identity")
        if any(
            row["model_identity_status"] == "repeated_within_dataset" for row in rows
        ):
            reasons.append("repeated_model_identifier_within_dataset")
        if any(
            row["control_identity_status"] == "repeated_within_model" for row in rows
        ):
            reasons.append("repeated_control_identifier_within_model")
        status = (
            "unresolved_source_identity"
            if reasons
            else "shared_native_assay_identifier"
            if len(model_scopes) > 1
            else "one_native_model_or_unit"
        )
        links.append(
            {
                "native_assay_id": assay_id,
                "control_occurrences": sorted(
                    row["control_occurrence"] for row in rows
                ),
                "native_model_scopes": len(model_scopes),
                "status": status,
                "reason_codes": reasons,
                "independent_confirmations": "not_established",
            }
        )
    laboratory_leads = []
    for label, rows in sorted(laboratory_occurrences.items()):
        scopes = {
            (row["collection_unit_id"], row["native_model_id"])
            for row in rows
            if row["native_model_id"] is not None
        }
        assay_ids = {_canonical(row["native_assay_id_field"]) for row in rows}
        if len(scopes) > 1 and len(assay_ids) > 1:
            laboratory_leads.append(
                {
                    "source_laboratory_label": label,
                    "control_occurrences": sorted(
                        row["control_occurrence"] for row in rows
                    ),
                    "status": "same_lab_label_identity_unresolved",
                }
            )
    return {
        "schema_version": "swedish-dating-control-occurrences.v1",
        "datasets": datasets,
        "models": models,
        "controls": controls,
        "assay_links": links,
        "laboratory_leads": laboratory_leads,
        "scope": "source_occurrences_only_not_independence_or_scientific_chronology",
        "source_authorization": "not_established_by_this_transformation",
    }
