"""Account for authorized native chronology controls without fitting ages."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from typing import Any

# These narrowly literal source labels are not a general ecological taxonomy.
_TERR = frozenset({"terrestrial plant macroremains", "terrestrial plant macrofossil"})
_AQUATIC = frozenset({"aquatic bryophytes"})


def _field(owner: Mapping[str, Any] | None, key: str) -> dict[str, Any]:
    if owner is None:
        return {"status": "parent_unavailable", "value": None}
    if key not in owner:
        return {"status": "omitted", "value": None}
    value = owner[key]
    if value is None:
        return {"status": "null", "value": None}
    if value == "" or value == [] or value == {}:
        return {"status": "empty", "value": value}
    return {"status": "reported", "value": value}


def _material(value: Any) -> str:
    if not isinstance(value, str):
        return "unknown_or_unclassified_source_material"
    literal = value.strip().casefold()
    if literal in _TERR:
        return "explicit_terrestrial_source_label_unreviewed"
    if literal in _AQUATIC:
        return "explicit_aquatic_source_label_unreviewed"
    return "unknown_or_unclassified_source_material"


def source_control_account(
    model_inventory: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Preserve reported controls and notes; source labels do not qualify dates.

    Input is the current authorized, source-reconciled model inventory. No
    control, field or model is deduplicated across datasets or treated as an
    independent physical core. Source model settings are not measurements.
    """
    models: list[dict[str, Any]] = []
    controls: list[dict[str, Any]] = []
    unit_presence: dict[tuple[str, str], dict[str, Any]] = defaultdict(dict)
    for dataset, inventory in sorted(model_inventory.items()):
        site, unit = inventory.get("site_id"), inventory.get("collection_unit_id")
        native_dataset = inventory.get("dataset_id")
        if (
            not isinstance(dataset, str)
            or not dataset
            or type(site) is not int
            or site <= 0
            or type(unit) is not int
            or unit <= 0
            or type(native_dataset) is not int
            or native_dataset <= 0
            or dataset != f"neotoma:dataset:{native_dataset}"
        ):
            raise ValueError("Native model inventory owner is invalid")
        field = inventory.get("chronologies")
        if not isinstance(field, Mapping) or type(field.get("present")) is not bool:
            raise ValueError("Native chronology container state is missing")
        wrappers = field.get("value")
        if not field["present"] and wrappers is not None:
            raise ValueError("An omitted chronology container cannot carry a value")
        if wrappers is not None and not isinstance(wrappers, list):
            raise ValueError("Native chronology container is not a list")
        container_status = (
            "omitted"
            if not field["present"]
            else "null"
            if wrappers is None
            else "empty"
            if not wrappers
            else "reported"
        )
        unit_id = f"neotoma:collection-unit:{unit}"
        summary: dict[str, Any] = {
            "dataset_id": dataset,
            "site_id": f"neotoma:site:{site}",
            "collection_unit_id": unit_id,
            "chronology_container_status": container_status,
            "model_occurrences": len(wrappers or []),
            "control_occurrences": 0,
            "material_reported": 0,
            "material_unclassified": 0,
            "terrestrial_literal_labels": 0,
            "aquatic_literal_labels": 0,
            "reservoir_reported": 0,
            "reservoir_nonnull_including_zero": 0,
            "model_notes_reported": 0,
            "evidence_scope": "source_occurrences_not_independent_controls_or_physical_cores",
            "offset_mixing_duration": "unavailable_without_qualified_units_application_lithology_accumulation_and_mixing_evidence",
        }
        unit_presence[(dataset, unit_id)] = summary
        for model_ordinal, wrapper in enumerate(wrappers or []):
            wrapper_field = _field(
                wrapper if isinstance(wrapper, Mapping) else None, "chronology"
            )
            record = (
                wrapper_field["value"]
                if isinstance(wrapper_field["value"], Mapping)
                else None
            )
            if wrapper_field["status"] == "reported" and record is None:
                wrapper_field["status"] = "invalid"
            native_model = _field(record, "chronologyid")
            model_value = native_model["value"]
            model_id = (
                f"neotoma:chronology:{unit}:{model_value}"
                if type(model_value) is int and model_value > 0
                else None
            )
            details_field = _field(record, "chronology")
            model_fields = (
                details_field["value"]
                if isinstance(details_field["value"], Mapping)
                else None
            )
            if details_field["status"] == "reported" and model_fields is None:
                details_field["status"] = "invalid"
            notes = _field(model_fields, "notes")
            control_field = _field(record, "chroncontrols")
            source_controls = control_field["value"]
            if control_field["status"] in {"reported", "empty"} and not isinstance(
                source_controls, list
            ):
                control_field = {"status": "invalid", "value": None}
                source_controls = None
            model_row = {
                "dataset_id": dataset,
                "site_id": f"neotoma:site:{site}",
                "collection_unit_id": unit_id,
                "model_ordinal": model_ordinal,
                "chronology_id": model_id,
                "native_model_id": native_model,
                "model_wrapper_status": wrapper_field["status"],
                "model_details_status": details_field["status"],
                "source_model_notes": notes,
                "control_container_status": control_field["status"],
                "control_occurrences": len(source_controls or []),
                "model_setting_interpretation": "source_report_only_not_measured_accumulation_hiatus_or_mixing",
                "selection": "unresolved",
            }
            models.append(model_row)
            summary["model_notes_reported"] += int(notes["status"] == "reported")
            for control_ordinal, source_control in enumerate(source_controls or []):
                control = (
                    source_control if isinstance(source_control, Mapping) else None
                )
                native_control = _field(control, "chroncontrolid")
                geo_field = _field(control, "geochron")
                geo = (
                    geo_field["value"]
                    if isinstance(geo_field["value"], Mapping)
                    else None
                )
                if geo_field["status"] == "reported" and geo is None:
                    geo_field["status"] = "invalid"
                material = _field(geo, "geochronmaterialdated")
                reservoir = _field(geo, "reservoir")
                classification = _material(material["value"])
                control_row = {
                    "dataset_id": dataset,
                    "site_id": f"neotoma:site:{site}",
                    "collection_unit_id": unit_id,
                    "model_ordinal": model_ordinal,
                    "chronology_id": model_id,
                    "control_ordinal": control_ordinal,
                    "native_control_id": native_control,
                    "geochron_status": geo_field["status"],
                    "dated_material": material,
                    "source_material_classification": classification,
                    "reservoir": reservoir,
                    "control_depth": _field(control, "depth"),
                    "control_age": _field(control, "chroncontrolage"),
                    "reservoir_unit_and_application": "unverified",
                    "offset_propagation": "not_performed_without_source_qualified_calibration_and_correction",
                    "independence": "not_established_source_occurrence_only",
                }
                controls.append(control_row)
                summary["control_occurrences"] += 1
                summary["material_reported"] += int(material["status"] == "reported")
                summary["material_unclassified"] += int(
                    classification == "unknown_or_unclassified_source_material"
                )
                summary["terrestrial_literal_labels"] += int(
                    classification == "explicit_terrestrial_source_label_unreviewed"
                )
                summary["aquatic_literal_labels"] += int(
                    classification == "explicit_aquatic_source_label_unreviewed"
                )
                summary["reservoir_reported"] += int(reservoir["status"] == "reported")
                summary["reservoir_nonnull_including_zero"] += int(
                    reservoir["value"] is not None
                )
    return {
        "models": models,
        "controls": controls,
        "unit_presence": [unit_presence[key] for key in sorted(unit_presence)],
        "scope": "authorized_native_source_occurrences_literal_fields_not_independent_or_scientifically_admitted",
    }
