"""Describe retained chronology controls without constructing sample ages."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from .review import _index


def describe_chronology_evidence(
    samples: list[dict[str, Any]],
    chronologies: list[dict[str, Any]],
    controls: list[dict[str, Any]],
    orphans: list[dict[str, Any]],
    conflicts: list[dict[str, Any]],
) -> tuple[dict[str, Any], ...]:
    """Count source wrappers and linked controls for assigned Swedish units.

    An identified model or a source control is an evidence lead, not a selected
    chronology, calibrated date, depth mapping, source right or recovery. Orphans
    are linked only by exact recorded parent identities; no identity is inferred.
    """
    samples_by_unit: dict[str, list[dict[str, Any]]] = defaultdict(list)
    _index(samples, "sample_id")
    for sample in samples:
        if sample.get("country_code") != "SE":
            continue
        unit = sample.get("collection_unit_id")
        site = sample.get("site_id")
        if (
            not isinstance(unit, str)
            or not unit
            or not isinstance(site, str)
            or not site
        ):
            raise ValueError("Swedish sample source owner is incomplete")
        if samples_by_unit[unit] and samples_by_unit[unit][0]["site_id"] != site:
            raise ValueError("Swedish collection unit has conflicting site owners")
        samples_by_unit[unit].append(sample)
    all_models = _index(chronologies, "chronology_id")
    _index(controls, "chronology_control_id")
    _index(orphans, "orphan_id")
    _index(conflicts, "conflict_id")
    models_by_unit: dict[str, list[dict[str, Any]]] = defaultdict(list)
    controls_by_unit: dict[str, list[dict[str, Any]]] = defaultdict(list)
    matched_orphans: dict[str, Counter[str]] = defaultdict(Counter)
    orphan_reasons: dict[str, Counter[str]] = defaultdict(Counter)
    control_conflicts: Counter[str] = Counter()
    for model in all_models.values():
        unit = model.get("collection_unit_id")
        if not isinstance(unit, str) or unit not in samples_by_unit:
            continue
        native_id = model.get("source_chronology_id")
        if native_id is not None and (type(native_id) is not int or native_id <= 0):
            raise ValueError("Source chronology identity must be positive or null")
        if model.get("country_code") != "SE" or any(
            model.get("site_id") != sample["site_id"]
            for sample in samples_by_unit[unit]
        ):
            raise ValueError("Chronology model owner differs from sample unit")
        models_by_unit[unit].append(model)
    for control in controls:
        unit = control.get("collection_unit_id")
        if not isinstance(unit, str) or unit not in samples_by_unit:
            continue
        model_id = control.get("chronology_id")
        if not isinstance(model_id, str):
            raise ValueError("Chronology control model identity is missing")
        matched_model = all_models.get(model_id)
        if matched_model is None or any(
            control.get(field) != matched_model.get(field)
            for field in ("collection_unit_id", "site_id", "country_code")
        ):
            raise ValueError("Chronology control owner differs from its model")
        if not isinstance(control.get("source_payload"), dict):
            raise ValueError("Chronology control source payload is missing")
        controls_by_unit[unit].append(control)
    for orphan in orphans:
        parent = orphan.get("parent_id")
        kind = orphan.get("entity_type")
        reason = orphan.get("reason")
        if not all(
            isinstance(value, str) and value for value in (parent, kind, reason)
        ):
            raise ValueError("Orphan parent, kind or reason is missing")
        if parent in samples_by_unit and kind == "chronology":
            matched_orphans[parent][kind] += 1
            orphan_reasons[parent][f"{kind}:{reason}"] += 1
        elif parent in all_models and kind == "chronology_control":
            unit = all_models[parent].get("collection_unit_id")
            if isinstance(unit, str) and unit in samples_by_unit:
                matched_orphans[unit][kind] += 1
                orphan_reasons[unit][f"{kind}:{reason}"] += 1
    control_index = _index(controls, "chronology_control_id")
    for conflict in conflicts:
        if conflict.get("conflict_kind") != "chronology_control_payload_conflict":
            continue
        subject = conflict.get("subject_id")
        primary = control_index.get(subject) if isinstance(subject, str) else None
        if primary is None:
            raise ValueError("Control conflict references a missing control")
        unit = primary.get("collection_unit_id")
        if isinstance(unit, str) and unit in samples_by_unit:
            control_conflicts[unit] += 1
    result = []
    for unit, owned_samples in sorted(samples_by_unit.items()):
        models = models_by_unit[unit]
        points = controls_by_unit[unit]
        identified = sum(
            type(model.get("source_chronology_id")) is int
            and model["source_chronology_id"] > 0
            for model in models
        )
        controls_with_age_and_depth = sum(
            point["source_payload"].get("chroncontrolage") is not None
            and point["source_payload"].get("depth") is not None
            for point in points
        )
        result.append(
            {
                "site_id": owned_samples[0]["site_id"],
                "collection_unit_id": unit,
                "sample_count": len(owned_samples),
                "sample_depth_present": sum(
                    s.get("source_depth") is not None for s in owned_samples
                ),
                "chronology_rows": len(models),
                "identified_chronology_rows": identified,
                "control_rows": len(points),
                "controls_with_age_and_depth_fields": controls_with_age_and_depth,
                "control_conflicts": control_conflicts[unit],
                "orphan_chronology_rows": matched_orphans[unit]["chronology"],
                "orphan_control_rows": matched_orphans[unit]["chronology_control"],
                "orphan_reason_counts": dict(sorted(orphan_reasons[unit].items())),
                "depth_age_mapping_status": "not_established",
            }
        )
    return tuple(result)


def reconcile_native_controls(
    raw_rows: list[dict[str, Any]],
    models: list[dict[str, Any]],
    controls: list[dict[str, Any]],
    conflicts: list[dict[str, Any]],
    selected_units: set[str],
) -> None:
    """Match distinct source controls by unit, model payload and control payload.

    A unit can appear in several downloaded datasets; identical native control
    occurrences are compared as one distinct source claim. This proves neither
    control multiplicity nor suitability for interpolating sample ages.
    """
    from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import (
        digest,
        optional_source_id,
    )

    model_index = _index(models, "chronology_id")
    native: set[tuple[str, str, str]] = set()
    for row in raw_rows:
        site = row.get("site")
        if not isinstance(site, dict):
            continue
        unit = site.get("collectionunit")
        if not isinstance(unit, dict):
            continue
        native_id = optional_source_id(unit.get("collectionunitid"))
        owner = f"neotoma:collection-unit:{native_id}"
        if native_id is None or owner not in selected_units:
            continue
        wrappers = unit.get("chronologies")
        if wrappers is None:
            continue
        if not isinstance(wrappers, list):
            raise ValueError("Native chronology collection is invalid")
        for wrapper in wrappers:
            model = wrapper.get("chronology") if isinstance(wrapper, dict) else None
            if model is None:
                continue
            if not isinstance(model, dict):
                raise ValueError("Native chronology wrapper is invalid")
            model_payload = {k: v for k, v in model.items() if k != "chroncontrols"}
            source_controls = model.get("chroncontrols")
            if source_controls is None:
                continue
            if not isinstance(source_controls, list):
                raise ValueError("Native chronology controls are invalid")
            for control in source_controls:
                if not isinstance(control, dict):
                    raise ValueError("Native chronology control is invalid")
                native.add((owner, digest(model_payload), digest(control)))
    primary_controls = _index(controls, "chronology_control_id")
    _index(conflicts, "conflict_id")
    source_controls = list(controls)
    conflict_subjects: set[str] = set()
    for conflict in conflicts:
        if conflict.get("conflict_kind") != "chronology_control_payload_conflict":
            continue
        subject = conflict.get("subject_id")
        primary = primary_controls.get(subject) if isinstance(subject, str) else None
        detail = conflict.get("detail")
        if (
            primary is None
            or not isinstance(detail, dict)
            or not isinstance(subject, str)
        ):
            raise ValueError("Control conflict references a missing control")
        if subject in conflict_subjects:
            raise ValueError("Control conflict subject is duplicated")
        conflict_subjects.add(subject)
        variants = detail.get("variants")
        if not isinstance(variants, list) or len(variants) < 2:
            raise ValueError("Control conflict variants are missing")
        for variant in variants:
            if not isinstance(variant, dict) or any(
                variant.get(field) != primary.get(field)
                for field in (
                    "chronology_control_id",
                    "chronology_id",
                    "collection_unit_id",
                    "site_id",
                    "country_code",
                )
            ):
                raise ValueError("Control conflict variant identity differs")
            source_controls.append(variant)
        primary_payload = primary.get("source_payload")
        if not isinstance(primary_payload, dict):
            raise ValueError("Control conflict primary payload is missing")
        payloads = [variant.get("source_payload") for variant in variants]
        if any(not isinstance(payload, dict) for payload in payloads):
            raise ValueError("Control conflict variant payload is missing")
        variant_digests = {digest(payload) for payload in payloads}
        if (
            len(variant_digests) != len(variants)
            or digest(primary_payload) not in variant_digests
        ):
            raise ValueError(
                "Control conflict variants do not contain distinct primary evidence"
            )
    projected: set[tuple[str, str, str]] = set()
    for control in source_controls:
        unit = control.get("collection_unit_id")
        if not isinstance(unit, str) or unit not in selected_units:
            continue
        identity = control.get("chronology_id")
        model = model_index.get(identity) if isinstance(identity, str) else None
        if model is None or model.get("collection_unit_id") != unit:
            raise ValueError("Projected chronology control model is missing or foreign")
        projected_model_payload, projected_control_payload = (
            model.get("source_payload"),
            control.get("source_payload"),
        )
        if not isinstance(projected_model_payload, dict) or not isinstance(
            projected_control_payload, dict
        ):
            raise ValueError("Projected chronology source payload is missing")
        projected.add(
            (unit, digest(projected_model_payload), digest(projected_control_payload))
        )
    if native != projected:
        raise ValueError("Native and projected chronology controls differ")
