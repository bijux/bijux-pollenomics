"""Synthetic lineage controls preserve unresolved identity and exposure."""

from fractions import Fraction

import pytest

from bijux_pollenomics_dev.source_completion.land_use.ancestry.controls import (
    PollenRow,
    common_driver_control,
    exposure_design,
    pollen_correspondence,
)
from bijux_pollenomics_dev.source_completion.land_use.ancestry.graph import (
    Source,
    assess_lineage,
    validation_disposition,
)


def test_edition_row_identity_requires_verified_cross_source_binding() -> None:
    older = (
        PollenRow("old-shared", "source-1", True),
        PollenRow("old-unknown", None, False),
    )
    newer = (
        PollenRow("new-shared", "source-1", True),
        PollenRow("new-only-row", "source-2", True),
    )
    result = pollen_correspondence(
        older, newer, predecessor_complete=True, successor_complete=True
    )
    assert result["shared_verified_identities"] == ["source-1"]
    assert result["unresolved_predecessor"] == ["old-unknown"]
    assert result["unresolved_successor"] == ["new-only-row"]
    assert result["successor_only"] == []
    with pytest.raises(ValueError, match="Repeated verified"):
        pollen_correspondence(
            (older[0], PollenRow("duplicate", "source-1", True)),
            newer,
            predecessor_complete=True,
            successor_complete=True,
        )
    complete = pollen_correspondence(
        (older[0],), newer, predecessor_complete=True, successor_complete=True
    )
    assert complete["successor_only"] == ["new-only-row"]


def test_shared_population_and_archaeology_aliases_are_not_independent() -> None:
    sources = (
        Source("population", "prior", (), True),
        Source("onset", "observation", (), True),
        Source("kk10", "model", ("population",), True),
        Source("archaeology-alias", "model", ("onset",), True),
        Source("hyde", "model", ("population", "archaeology-alias"), True),
        Source("missing-methods", "model", (), False),
    )
    shared = assess_lineage(sources, "kk10", "hyde", reference_reviewed=True)
    assert shared.shared == ("population",)
    assert (
        validation_disposition(shared, matched_support=True) == "withheld_shared_input"
    )
    reused = assess_lineage(sources, "onset", "hyde", reference_reviewed=True)
    assert (
        validation_disposition(reused, matched_support=True) == "withheld_shared_input"
    )
    unknown = assess_lineage(
        sources, "kk10", "missing-methods", reference_reviewed=True
    )
    assert (
        validation_disposition(unknown, matched_support=True)
        == "withheld_unresolved_ancestry"
    )


def test_exposed_cases_and_posthoc_threshold_remain_exploratory() -> None:
    all_seen = exposure_design(
        ("one", "two"),
        ("one", "two"),
        threshold_predeclared=True,
        threshold_changed_after_view=True,
    )
    assert all_seen["untouched_case_ids"] == []
    assert all_seen["design_status"] == "exploratory"
    with pytest.raises(ValueError, match="identities"):
        exposure_design(
            ("one",),
            ("other",),
            threshold_predeclared=False,
            threshold_changed_after_view=False,
        )
    unknown = exposure_design(
        ("one",), (), threshold_predeclared=False, threshold_changed_after_view=False
    )
    assert unknown["design_status"] == "unresolved_without_prospective_declaration"


def test_shared_driver_explains_synthetic_covariance_without_inference() -> None:
    control = common_driver_control()
    covariance = control["raw_covariance"]
    assert isinstance(covariance, str)
    assert Fraction(covariance) > 0
    assert control["left_residuals"] == control["right_residuals"] == ["0"] * 4
    assert control["inferential_claim"] == "withheld_too_few_independent_blocks"
    assert control["causality"] == "not_established"
