"""Relate authorized dating-control occurrences to retained profile contrasts."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any


def _number(value: Any) -> Decimal | None:
    if type(value) is int:
        return Decimal(value)
    if (
        isinstance(value, dict)
        and value.keys() == {"kind", "value"}
        and value["kind"] == "decimal"
        and isinstance(value["value"], str)
    ):
        try:
            result = Decimal(value["value"])
        except InvalidOperation:
            return None
        return result if result.is_finite() else None
    return None


def distinct_documented_measurements(graph: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Find distinct documented measurements without asserting independence."""
    groups: dict[str, list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]]] = (
        defaultdict(list)
    )
    unresolved = {
        occurrence
        for link in graph["assay_links"]
        if link["status"] == "unresolved_source_identity"
        for occurrence in link["control_occurrences"]
    }
    for row in graph["controls"]:
        if (
            row["model_identity_status"] != "reported"
            or row["control_identity_status"] != "reported"
            or row["control_occurrence"] in unresolved
        ):
            continue
        source = row["source_control"]
        if not isinstance(source, dict) or source.get("kind") != "object":
            continue
        fields = source["fields"]
        geo = fields.get("geochron")
        if not isinstance(geo, dict) or geo.get("kind") != "object":
            continue
        groups[row["model_occurrence"]].append((row, fields, geo["fields"]))
    found = []
    for model, rows in groups.items():
        for index, (first, first_fields, first_geo) in enumerate(rows):
            for second, second_fields, second_geo in rows[index + 1 :]:
                ids = [first_geo.get("geochronid"), second_geo.get("geochronid")]
                labs = [first_geo.get("labnumber"), second_geo.get("labnumber")]
                ages = [
                    _number(first_geo.get("geochronage")),
                    _number(second_geo.get("geochronage")),
                ]
                depths = [
                    _number(first_fields.get("depth")),
                    _number(second_fields.get("depth")),
                ]
                if (
                    any(type(value) is not int or value <= 0 for value in ids)
                    or ids[0] == ids[1]
                    or any(not isinstance(lab, str) or not lab.strip() for lab in labs)
                    or labs[0] == labs[1]
                    or None in ages
                    or ages[0] == ages[1]
                    or None in depths
                    or depths[0] == depths[1]
                    or any(
                        geo.get("geochrontype") != "Carbon-14"
                        or not isinstance(geo.get("geochronmaterialdated"), str)
                        or not geo["geochronmaterialdated"].strip()
                        for geo in (first_geo, second_geo)
                    )
                ):
                    continue
                found.append(
                    {
                        "model_occurrence": model,
                        "control_occurrences": [
                            first["control_occurrence"],
                            second["control_occurrence"],
                        ],
                        "native_assay_ids": ids,
                        "material_or_calibration_independence": "not_established",
                    }
                )
                break
            else:
                continue
            break
    return found


def profile_consequences(
    graph: Mapping[str, Any], retained: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Describe reported support without selecting a model or proving independence.

    The caller must use the graph from its current authorized source transaction
    and separately bind the retained report to its source identity.
    """
    controls = {row["control_occurrence"]: row for row in graph["controls"]}
    if len(controls) != len(graph["controls"]):
        raise ValueError("Repeated native control occurrence")
    by_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for link in graph["assay_links"]:
        for occurrence in link["control_occurrences"]:
            if occurrence not in controls:
                raise ValueError("Assay link lacks its source occurrence")
            by_model[controls[occurrence]["model_occurrence"]].append(link)
    pair_windows: dict[tuple[int, int, int, int], list[dict[str, Any]]] = defaultdict(
        list
    )
    window_keys = set()
    for row in retained["window_rows"]:
        key = (
            row["native_dataset_id"],
            row["native_collection_unit_id"],
            row["reference_chronology_id"],
            row["alternative_chronology_id"],
        )
        if any(type(identity) is not int or identity <= 0 for identity in key):
            raise ValueError("Retained profile owner is not a positive native ID")
        window = row["window_index"]
        if type(window) is not int or window < 0 or (*key, window) in window_keys:
            raise ValueError("Retained profile window identity is invalid or repeated")
        window_keys.add((*key, window))
        pair_windows[key].append(row)
    result = []
    seen = set()
    for model in graph["models"]:
        key = model["model_occurrence"]
        if key in seen:
            raise ValueError("Repeated native model occurrence")
        seen.add(key)
        matching = []
        if model["model_identity_status"] == "reported":
            for (dataset, unit, first, second), rows in pair_windows.items():
                if (
                    dataset == model["dataset_id"]
                    and unit == model["collection_unit_id"]
                    and model["native_model_id"]
                    in (
                        first,
                        second,
                    )
                ):
                    matching.append(
                        {
                            "reference_model_id": first,
                            "alternative_model_id": second,
                            "windows": [
                                {
                                    name: row[name]
                                    for name in (
                                        "window_index",
                                        "younger_cal_bp",
                                        "older_cal_bp_exclusive",
                                        "status",
                                        "reference_samples",
                                        "alternative_samples",
                                        "shared_sample_count",
                                    )
                                }
                                for row in rows
                            ],
                        }
                    )
        links = by_model.get(key, [])
        result.append(
            {
                "dataset_id": model["dataset_id"],
                "site_id": model["site_id"],
                "collection_unit_id": model["collection_unit_id"],
                "model_occurrence": key,
                "native_model_id": model["native_model_id"],
                "model_identity_status": model["model_identity_status"],
                "source_control_status": model["control_field_status"],
                "shared_assay_ids": sorted(
                    {
                        x["native_assay_id"]
                        for x in links
                        if x["status"] == "shared_native_assay_identifier"
                    }
                ),
                "unresolved_assay_ids": sorted(
                    {
                        x["native_assay_id"]
                        for x in links
                        if x["status"] == "unresolved_source_identity"
                    }
                ),
                "retained_profile_support": matching,
                "retained_profile_status": "reported_conditional"
                if matching
                else "unavailable",
                "independent_confirmation": "not_established",
                "uncertainty_consequence": "not_quantified_shared_controls_do_not_establish_independence",
            }
        )
    return result
