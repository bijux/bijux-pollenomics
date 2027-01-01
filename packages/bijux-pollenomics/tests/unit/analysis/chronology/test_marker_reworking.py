"""Exact finite controls for marker mixture identifiability."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.marker_reworking import (
    MarkerMixture,
    separation,
)


def model(
    lower: F,
    upper: F,
    ages: tuple[str, str],
    in_situ: F,
    redeposited: F,
    fraction: F,
    **overrides: str,
) -> MarkerMixture:
    support = {
        "source_id": "synthetic-source",
        "core_id": "synthetic-core",
        "depth_unit": "cm",
        "age_definition": "synthetic-category",
        "sampling_unit": "marker",
    }
    support.update(overrides)
    return MarkerMixture(
        lower,
        upper,
        ages,
        in_situ,
        redeposited,
        fraction,
        support["source_id"],
        support["core_id"],
        support["depth_unit"],
        support["age_definition"],
        support["sampling_unit"],
    )


def test_overlapping_component_laws_do_not_identify_mixture_fraction() -> None:
    in_situ = model(F(0), F(1), ("young", "old"), F(1, 2), F(1, 2), F(0))
    reworked = model(F(0), F(1), ("young", "old"), F(1, 2), F(1, 2), F(1))
    assert (
        in_situ.sample_law(2) == reworked.sample_law(2) == (F(1, 4), F(1, 2), F(1, 4))
    )
    assert separation(in_situ, reworked, count=2) == 0


def test_anchored_components_yield_a_nonzero_separation_and_valid_error_bound() -> None:
    null = model(F(0), F(1), ("young", "old"), F(0), F(1), F(0))
    alternative = model(F(0), F(1), ("young", "old"), F(0), F(1), F(1, 2))
    assert null.sample_law(2) == (F(1), F(0), F(0))
    assert alternative.sample_law(2) == (F(1, 4), F(1, 2), F(1, 4))
    tv = separation(null, alternative, count=2)
    assert tv == F(3, 4)
    assert (1 - tv) / 2 == F(1, 8)
    different_depth = model(F(1), F(2), ("young", "old"), F(0), F(1), F(0))
    with pytest.raises(ValueError, match="axes"):
        separation(null, different_depth, count=2)
    with pytest.raises(ValueError, match="marker count"):
        null.sample_law(0)


def test_mismatched_provenance_units_and_blank_age_labels_are_refused() -> None:
    baseline = model(F(0), F(1), ("young", "old"), F(0), F(1), F(0))
    for field, value in (
        ("source_id", "other-source"),
        ("core_id", "other-core"),
        ("depth_unit", "m"),
        ("age_definition", "other-age"),
        ("sampling_unit", "batch"),
    ):
        other = model(F(0), F(1), ("young", "old"), F(0), F(1), F(0), **{field: value})
        with pytest.raises(ValueError, match="axes"):
            separation(baseline, other, count=2)
    with pytest.raises(ValueError, match="invalid"):
        model(F(0), F(1), ("young", "  "), F(0), F(1), F(0))
    with pytest.raises(ValueError, match="invalid"):
        model(F(0), F(1), ("young", "old"), F(0), F(1), F(0), core_id="  ")
