"""Evidence descriptions must not imply absent observations."""

from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics.evidence.surfaces.posture import (
    _interaction_posture_for,
    _rationale_for,
)


@pytest.mark.parametrize("has_human", [False, True])
@pytest.mark.parametrize("has_context", [False, True])
@pytest.mark.parametrize("mapped", [0, 1])
def test_confidence_requires_mapped_animal_human_and_dated_context(
    has_human: bool, has_context: bool, mapped: int
) -> None:
    review = cast(Any, SimpleNamespace(blocking_reasons=()))
    result = _interaction_posture_for(
        contribution_role="direct",
        dataset_review=review,
        has_dated_animal=bool(mapped),
        has_dated_human=has_human,
        has_time_aware_context=has_context,
    )
    assert result == (
        "increases_confidence"
        if has_human and has_context and mapped
        else "suggestive_only"
    )


def test_sample_only_support_does_not_claim_mapped_localities() -> None:
    bundle = cast(Any, SimpleNamespace(project_summaries=()))
    lines = _rationale_for(
        species_name="Ovis aries",
        contribution_role="direct",
        interaction_posture="suggestive_only",
        has_human_direct=False,
        has_dated_animal=False,
        has_dated_human=False,
        has_time_aware_context=False,
        normalization_bundle=bundle,
        species_localities=(),
    )
    assert any("sample" in line.lower() for line in lines)
    assert not any("has tracked mapped locality rows" in line.lower() for line in lines)


def test_empty_human_evidence_surface_does_not_claim_a_mapped_layer() -> None:
    from bijux_pollenomics.evidence.surfaces import build_atlas_evidence_surface

    surface = build_atlas_evidence_surface(
        countries=("Sweden",),
        human_localities=(),
        context_points=(),
        include_tracked_nonhuman_review=False,
    )
    human = next(
        row for row in surface.species_rows if row.species_latin_name == "Homo sapiens"
    )
    layer = next(
        row for row in surface.layers if row.layer_key == "homo_sapiens_direct"
    )
    assert human.mapped_direct_record_count == 0
    assert human.contribution_role != "direct"
    assert not layer.mapped
    assert layer.feature_count == 0
    assert all("is direct because" not in line for line in human.rationale)
