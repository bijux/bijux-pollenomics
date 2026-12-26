"""Chronology controls remain evidence, not fabricated sample ages."""

from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_age_recovery.controls import (
    describe_chronology_evidence,
)


def sources() -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    samples: list[dict[str, Any]] = [
        {
            "sample_id": "s",
            "country_code": "SE",
            "collection_unit_id": "u",
            "site_id": "site",
            "source_depth": 0,
        }
    ]
    models: list[dict[str, Any]] = [
        {
            "chronology_id": "model",
            "collection_unit_id": "u",
            "site_id": "site",
            "country_code": "SE",
            "source_chronology_id": None,
        }
    ]
    controls: list[dict[str, Any]] = [
        {
            "chronology_control_id": "control",
            "chronology_id": "model",
            "collection_unit_id": "u",
            "site_id": "site",
            "country_code": "SE",
            "source_payload": {"depth": None, "chroncontrolage": None},
        }
    ]
    orphans: list[dict[str, Any]] = [
        {
            "orphan_id": "o1",
            "parent_id": "u",
            "entity_type": "chronology",
            "reason": "missing_source_identifier",
        },
        {
            "orphan_id": "o2",
            "parent_id": "model",
            "entity_type": "chronology_control",
            "reason": "missing_source_identifier",
        },
    ]
    return samples, models, controls, orphans, []


def test_null_placeholders_and_orphans_are_distinct_from_identified_chronology() -> (
    None
):
    samples, models, controls, orphans, conflicts = sources()
    (row,) = describe_chronology_evidence(samples, models, controls, orphans, conflicts)
    assert row["sample_depth_present"] == 1
    assert row["chronology_rows"] == row["control_rows"] == 1
    assert (
        row["identified_chronology_rows"]
        == row["controls_with_age_and_depth_fields"]
        == 0
    )
    assert row["orphan_chronology_rows"] == row["orphan_control_rows"] == 1
    assert row["depth_age_mapping_status"] == "not_established"
    models[0]["source_chronology_id"] = 2
    controls[0]["source_payload"] = {"depth": 0, "chroncontrolage": 0}
    (row,) = describe_chronology_evidence(samples, models, controls, orphans, conflicts)
    assert (
        row["identified_chronology_rows"]
        == row["controls_with_age_and_depth_fields"]
        == 1
    )
    assert row["depth_age_mapping_status"] == "not_established"


@pytest.mark.parametrize(
    "mutation",
    ["wrong_model_site", "wrong_control_unit", "missing_model", "duplicate_orphan"],
)
def test_foreign_owners_and_duplicate_orphans_are_refused(mutation: str) -> None:
    samples, models, controls, orphans, conflicts = sources()
    if mutation == "wrong_model_site":
        models[0]["site_id"] = "other"
    if mutation == "wrong_control_unit":
        controls[0]["site_id"] = "other"
    if mutation == "missing_model":
        controls[0]["chronology_id"] = "other"
    if mutation == "duplicate_orphan":
        orphans.append(dict(orphans[0]))
    with pytest.raises(ValueError):
        describe_chronology_evidence(samples, models, controls, orphans, conflicts)


def test_one_unit_cannot_silently_combine_different_site_owners() -> None:
    samples, models, controls, orphans, conflicts = sources()
    samples.append({**samples[0], "sample_id": "other", "site_id": "different"})
    with pytest.raises(ValueError, match="conflicting site owners"):
        describe_chronology_evidence(samples, models, controls, orphans, conflicts)


@pytest.mark.parametrize("source_id", [0, -1, True, "2"])
def test_invalid_model_identity_is_not_an_unidentified_placeholder(
    source_id: object,
) -> None:
    samples, models, controls, orphans, conflicts = sources()
    models[0]["source_chronology_id"] = source_id
    with pytest.raises(ValueError, match="positive or null"):
        describe_chronology_evidence(samples, models, controls, orphans, conflicts)


def test_native_control_membership_is_distinct_from_repeated_download_rows() -> None:
    from bijux_pollenomics_dev.source_completion.swedish_age_recovery.controls import (
        reconcile_native_controls,
    )

    unit = "neotoma:collection-unit:4"
    model_payload = {"chronologyid": 8, "chronology": {"modelagetype": "years BP"}}
    point = {"chroncontrolid": 10, "depth": 2, "chroncontrolage": 0}
    raw: list[dict[str, Any]] = [
        {
            "site": {
                "collectionunit": {
                    "collectionunitid": 4,
                    "chronologies": [
                        {"chronology": {**model_payload, "chroncontrols": [point]}}
                    ],
                }
            }
        }
    ]
    models: list[dict[str, Any]] = [
        {
            "chronology_id": "m",
            "collection_unit_id": unit,
            "source_payload": model_payload,
        }
    ]
    controls: list[dict[str, Any]] = [
        {
            "chronology_control_id": "c",
            "chronology_id": "m",
            "collection_unit_id": unit,
            "source_payload": point,
        }
    ]
    reconcile_native_controls(raw + raw, models, controls, [], {unit})
    with pytest.raises(ValueError, match="controls differ"):
        reconcile_native_controls(
            raw,
            models,
            [{**controls[0], "source_payload": {**point, "depth": 3}}],
            [],
            {unit},
        )
    with pytest.raises(ValueError, match="controls differ"):
        reconcile_native_controls(raw, models, [], [], {unit})
    with pytest.raises(ValueError, match="missing or foreign"):
        reconcile_native_controls(
            raw, models, [{**controls[0], "chronology_id": "foreign"}], [], {unit}
        )


def test_conflicting_control_variants_are_all_reconciled_without_selection() -> None:
    from bijux_pollenomics_dev.source_completion.swedish_age_recovery.controls import (
        reconcile_native_controls,
    )

    unit = "neotoma:collection-unit:4"
    model_payload = {"chronologyid": 8}
    first = {"chroncontrolid": 10, "depth": 1}
    second = {"chroncontrolid": 10, "depth": 2}
    raw: list[dict[str, Any]] = [
        {
            "site": {
                "collectionunit": {
                    "collectionunitid": 4,
                    "chronologies": [
                        {
                            "chronology": {
                                **model_payload,
                                "chroncontrols": [first, second],
                            }
                        }
                    ],
                }
            }
        }
    ]
    models: list[dict[str, Any]] = [
        {
            "chronology_id": "m",
            "collection_unit_id": unit,
            "source_payload": model_payload,
        }
    ]
    primary: dict[str, Any] = {
        "chronology_control_id": "c",
        "chronology_id": "m",
        "collection_unit_id": unit,
        "site_id": "site",
        "country_code": "SE",
        "source_payload": first,
    }
    alternative = {**primary, "source_payload": second}
    conflict: dict[str, Any] = {
        "conflict_id": "conflict",
        "conflict_kind": "chronology_control_payload_conflict",
        "subject_id": "c",
        "detail": {"variants": [primary, alternative]},
    }
    reconcile_native_controls(raw, models, [primary], [conflict], {unit})
    with pytest.raises(ValueError, match="controls differ"):
        reconcile_native_controls(raw, models, [primary], [], {unit})
    with pytest.raises(ValueError, match="subject is duplicated"):
        reconcile_native_controls(
            raw,
            models,
            [primary],
            [conflict, {**conflict, "conflict_id": "other"}],
            {unit},
        )
    conflict["detail"]["variants"][1] = primary
    with pytest.raises(ValueError, match="distinct primary evidence"):
        reconcile_native_controls(raw, models, [primary], [conflict], {unit})
    conflict["detail"]["variants"][1] = {**alternative, "collection_unit_id": "other"}
    with pytest.raises(ValueError, match="identity differs"):
        reconcile_native_controls(raw, models, [primary], [conflict], {unit})
