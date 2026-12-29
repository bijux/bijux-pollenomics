"""A conditional synthetic exercise cannot stand in for physical core evidence."""

import math

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.synthetic_mixing import (
    mix_layers,
    physical_evidence_refusals,
    synthetic_control,
)


def test_zero_mixing_hiatus_and_two_accumulations() -> None:
    control = synthetic_control()
    slow, fast = control["scenarios"]
    assert control["status"] == "synthetic_control_not_real_core_evidence"
    assert slow["accumulation_cm_per_year"] != fast["accumulation_cm_per_year"]
    for row in (slow, fast):
        assert row["zero_mixing"] == control["synthetic_source"]
        assert row["mixed_with_hiatus"] == pytest.approx(control["synthetic_source"])
        assert 0 < row["transition_jump_after"] < row["transition_jump_before"]
        assert all(0 <= value <= 1 for value in row["mixed_surface_layer"])
    assert slow["transition_jump_after"] < fast["transition_jump_after"]
    assert all(
        value == original
        for depth, value, original in zip(
            fast["depth_centres_cm"],
            fast["mixed_surface_layer"],
            control["synthetic_source"],
            strict=True,
        )
        if depth > control["surface_layer_depth_cm"]
    )


def test_normalized_kernel_does_not_claim_mass_conservation_at_boundaries() -> None:
    mixed = mix_layers([0, 1, 2], [1, 0, 0], 2)
    assert mixed == pytest.approx([2 / 3, 1 / 4, 0])
    assert sum(mixed) == pytest.approx(11 / 12)


@pytest.mark.parametrize(
    "depths,values,radius,hiatus,surface",
    [
        ([0, 1], [0], 1, (), None),
        ([0, 0], [0, 1], 1, (), None),
        ([0, math.nan], [0, 1], 1, (), None),
        ([0, 1], [0, 1], -1, (), None),
        ([0, 1], [0, 2], 1, (), None),
        ([0, 1], [0, 1], 1, (1,), None),
        ([0, 1], [0, 1], 1, (), math.inf),
    ],
)
def test_invalid_exercise_inputs_are_refused(
    depths: list[float],
    values: list[float],
    radius: float,
    hiatus: tuple[int, ...],
    surface: float | None,
) -> None:
    with pytest.raises(ValueError):
        mix_layers(
            depths, values, radius, hiatus_after=hiatus, surface_depth_cm=surface
        )


def test_each_registered_dataset_has_an_explicit_physical_evidence_refusal() -> None:
    sample = {
        "dataset_id": "d1",
        "site_id": "s1",
        "collection_unit_id": "u1",
        "country_code": "SE",
    }
    unassigned = {
        "dataset_id": "d2",
        "site_id": "s2",
        "collection_unit_id": "u2",
        "country_code": "UNASSIGNED",
    }
    rows = physical_evidence_refusals([sample, sample, unassigned])
    assert len(rows) == 2
    assert {row["country_code"] for row in rows} == {"SE", "UNASSIGNED"}
    assert all(
        row["status"] == "not_assessed_no_qualified_physical_inputs_supplied"
        for row in rows
    )
    with pytest.raises(ValueError, match="inconsistent owners"):
        physical_evidence_refusals([sample, {**sample, "collection_unit_id": "other"}])
