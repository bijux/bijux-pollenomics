"""Chronology model and control relational projection."""

from __future__ import annotations

from collections.abc import Mapping
import copy

from ...chronology.default_assertions import native_default_assertion
from ..diagnostics import add_conflict, add_orphan, register_record
from ..identifiers import (
    digest,
    invalid_default_chronology_reference,
    invalid_source_reference,
    optional_source_id,
    source_reference_matches,
)
from ..source_payloads import copy_source_payload_excluding
from ..state import RelationalBuildState
from .parent_refusals import native_rows


def project_chronologies(
    state: RelationalBuildState,
    *,
    unit: Mapping[str, object],
    unit_source_id: str,
    unit_id: str,
    dataset_id: str,
    site_id: str,
    country_code: str,
) -> tuple[str | None, dict[str, str]]:
    invalid_default = invalid_default_chronology_reference(
        unit.get("defaultchronology")
    )
    default_source_id = (
        None if invalid_default else optional_source_id(unit.get("defaultchronology"))
    )
    if invalid_default:
        add_orphan(
            state.orphans,
            "collection_unit",
            unit_id,
            "invalid_default_chronology_reference",
            source_value=unit.get("defaultchronology"),
        )
    chronology_ids_by_source: dict[str, str] = {}
    flagged_default_ids: set[str] = set()
    flagged_by_age_type: dict[str, set[str]] = {}
    missing_flag_age_type = False
    chronologies = native_rows(
        state, unit, "chronologies", entity_type="collection_unit", parent_id=unit_id
    )
    state.source_counts["chronology_rows"] += len(chronologies)
    for wrapper in chronologies:
        if not isinstance(wrapper, Mapping):
            add_orphan(
                state.orphans,
                "collection_unit",
                unit_id,
                "invalid_chronology_row",
                source_value=wrapper,
                excluded_source_row_counts={"chronology_rows": 1},
            )
            continue
        chronology = wrapper.get("chronology")
        if not isinstance(chronology, Mapping):
            add_orphan(
                state.orphans,
                "collection_unit",
                unit_id,
                "missing_chronology_payload",
                source_value=wrapper,
                excluded_source_row_counts={"chronology_rows": 1},
            )
            continue
        invalid_id = invalid_source_reference(chronology.get("chronologyid"))
        chronology_source_id = (
            None if invalid_id else optional_source_id(chronology.get("chronologyid"))
        )
        if chronology_source_id is None:
            add_orphan(
                state.orphans,
                "chronology",
                unit_id,
                "invalid_source_identifier"
                if invalid_id
                else "missing_source_identifier",
                source_value=chronology.get("chronologyid"),
            )
            chronology_key = f"unidentified:{digest(dict(chronology))[:20]}"
        else:
            chronology_key = chronology_source_id
        chronology_id = f"neotoma:chronology:{unit_source_id}:{chronology_key}"
        if chronology_source_id is not None:
            chronology_ids_by_source[chronology_source_id] = chronology_id
        chronology_metadata = chronology.get("chronology")
        default_status = native_default_assertion(chronology_metadata)
        if default_status == "malformed":
            add_orphan(
                state.orphans,
                "chronology",
                chronology_id,
                "invalid_chronology_default_assertion",
                source_value=(
                    chronology_metadata.get("isdefault")
                    if isinstance(chronology_metadata, Mapping)
                    else chronology_metadata
                ),
            )
        if not isinstance(chronology_metadata, Mapping):
            chronology_metadata = {}
        source_is_default = default_status == "asserted"
        if source_is_default and chronology_source_id is not None:
            flagged_default_ids.add(chronology_source_id)
            age_type = chronology_metadata.get("modelagetype")
            if isinstance(age_type, str) and age_type.strip():
                flagged_by_age_type.setdefault(age_type.strip(), set()).add(
                    chronology_source_id
                )
            else:
                missing_flag_age_type = True
        register_record(
            state.tables["chronologies"],
            {
                "chronology_id": chronology_id,
                "source_chronology_id": chronology.get("chronologyid"),
                "collection_unit_id": unit_id,
                "site_id": site_id,
                "country_code": country_code,
                "selected_by_collection_unit_reference": (
                    source_reference_matches(chronology_source_id, default_source_id)
                ),
                "source_is_default_assertion": (
                    None if default_status == "malformed" else source_is_default
                ),
                "source_payload": copy_source_payload_excluding(
                    chronology, "chroncontrols"
                ),
                "source_snapshot_id": state.source_snapshot_id,
                "build_id": state.build_id,
            },
            id_field="chronology_id",
            conflicts=state.conflicts,
            conflict_kind="chronology_payload_conflict",
            occurrence_counts=state.registered_occurrences,
        )
        project_chronology_controls(
            state,
            chronology=chronology,
            chronology_id=chronology_id,
            unit_id=unit_id,
            site_id=site_id,
            country_code=country_code,
        )

    # Neotoma permits one default chronology *per age type*. The collection
    # unit's scalar reference selects one chronology for its own presentation.
    duplicate_age_types = {
        age_type: ids for age_type, ids in flagged_by_age_type.items() if len(ids) > 1
    }
    missing_flag_age_type = missing_flag_age_type or len(flagged_default_ids) != sum(
        len(ids) for ids in flagged_by_age_type.values()
    )
    if (
        duplicate_age_types
        or missing_flag_age_type
        or (
            default_source_id is not None
            and default_source_id not in flagged_default_ids
        )
    ):
        add_conflict(
            state.conflicts,
            "default_chronology_assertions_conflict",
            dataset_id,
            {
                "collection_unit_id": unit_id,
                "explicit_default_chronology_id": (
                    f"neotoma:chronology:{unit_source_id}:{default_source_id}"
                    if default_source_id is not None
                    else None
                ),
                "source_flagged_default_chronology_ids": [
                    f"neotoma:chronology:{unit_source_id}:{source_id}"
                    for source_id in sorted(flagged_default_ids)
                ],
                "duplicate_default_age_types": {
                    age_type: sorted(ids)
                    for age_type, ids in sorted(duplicate_age_types.items())
                },
                "governing_selection": "collection_unit.defaultchronology",
            },
        )
    if (
        default_source_id is not None
        and default_source_id not in chronology_ids_by_source
    ):
        add_orphan(
            state.orphans,
            "collection_unit",
            unit_id,
            "default_chronology_not_found",
            source_value=unit.get("defaultchronology"),
        )
    return default_source_id, chronology_ids_by_source


def project_chronology_controls(
    state: RelationalBuildState,
    *,
    chronology: Mapping[str, object],
    chronology_id: str,
    unit_id: str,
    site_id: str,
    country_code: str,
) -> None:
    controls = native_rows(
        state,
        chronology,
        "chroncontrols",
        entity_type="chronology",
        parent_id=chronology_id,
    )
    state.source_counts["chronology_control_rows"] += len(controls)
    for control in controls:
        if not isinstance(control, Mapping):
            add_orphan(
                state.orphans,
                "chronology",
                chronology_id,
                "invalid_chronology_control_row",
                source_value=control,
                excluded_source_row_counts={"chronology_control_rows": 1},
            )
            continue
        invalid_id = invalid_source_reference(control.get("chroncontrolid"))
        control_source_id = (
            None if invalid_id else optional_source_id(control.get("chroncontrolid"))
        )
        if control_source_id is None:
            add_orphan(
                state.orphans,
                "chronology_control",
                chronology_id,
                "invalid_source_identifier"
                if invalid_id
                else "missing_source_identifier",
                source_value=control.get("chroncontrolid"),
            )
            control_key = f"unidentified:{digest(dict(control))[:20]}"
        else:
            control_key = control_source_id
        control_id = f"{chronology_id}:control:{control_key}"
        register_record(
            state.tables["chronology_controls"],
            {
                "chronology_control_id": control_id,
                "source_chronology_control_id": control.get("chroncontrolid"),
                "chronology_id": chronology_id,
                "collection_unit_id": unit_id,
                "site_id": site_id,
                "country_code": country_code,
                "source_payload": copy.deepcopy(dict(control)),
                "source_snapshot_id": state.source_snapshot_id,
                "build_id": state.build_id,
            },
            id_field="chronology_control_id",
            conflicts=state.conflicts,
            conflict_kind="chronology_control_payload_conflict",
            occurrence_counts=state.registered_occurrences,
        )
