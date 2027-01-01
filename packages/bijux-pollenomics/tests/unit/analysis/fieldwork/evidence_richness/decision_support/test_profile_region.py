"""Qualify finite preference witnesses through the maintained locality scorer."""

from dataclasses import replace

import pytest

from bijux_pollenomics.adna.domain.locality import locality_group_key
from bijux_pollenomics.analysis.fieldwork.evidence_richness.decision_support.profile_region import (
    compare_owners,
    evaluate_profile_region,
    rank_extrema,
)
from bijux_pollenomics.analysis.propagation.candidates import (
    CandidateSiteContext,
    resolve_ranking_profile,
    score_candidate_site,
)
from bijux_pollenomics.analysis.propagation.candidates.profiles import ScoringWeights
from tests.unit.analysis.propagation.candidates.support import locality


def _context(
    token: str, samples: int, points: int, layers: int
) -> CandidateSiteContext:
    return CandidateSiteContext(
        locality=locality(samples, locality_token=f"shared:sweden:{token}"),
        nearby_context_points=points,
        nearby_context_layer_count=layers,
        time_aware_context_points=points,
        temporal_overlap_points=points,
    )


def _profile(name: str, weights: ScoringWeights):
    return replace(
        resolve_ranking_profile("atlas_exploration"), profile_name=name, weights=weights
    )


def test_full_profile_witnesses_capture_real_scorer_reversal() -> None:
    dense = _context("dense", 6, 1, 1)
    contextual = _context("contextual", 1, 10, 4)
    density = _profile("density", ScoringWeights(1.0, 0.0, 0.0, 0.0))
    context = _profile("context", ScoringWeights(0.0, 0.0, 0.0, 1.0))
    region = evaluate_profile_region((dense, contextual), (density, context))
    left, right = (
        locality_group_key(dense.locality),
        locality_group_key(contextual.locality),
    )
    pair = compare_owners(region, left, right)
    assert pair.left_ahead == ("density",)
    assert pair.right_ahead == ("context",)
    assert pair.tied == ()
    best, worst = rank_extrema(region, left)
    assert (best.profile, best.rank, worst.profile, worst.rank) == (
        "density",
        1,
        "context",
        2,
    )
    for profile, witness in zip((density, context), region.by_owner[left], strict=True):
        actual = score_candidate_site(dense, profile=profile)
        assert (witness.status, witness.score) == (
            actual.ranking_status,
            actual.total_score,
        )
    reversed_region = evaluate_profile_region((contextual, dense), (density, context))
    assert reversed_region.by_owner == region.by_owner


def test_clipping_and_rounded_ties_do_not_become_distinct_scientific_ranks() -> None:
    left, right = _context("a", 2, 2, 1), _context("b", 3, 3, 1)
    clipped = replace(
        _profile("clipped", ScoringWeights(1.0, 0.0, 0.0, 0.0)),
        missingness_penalty_scale=100.0,
        max_missingness_penalty=100.0,
    )
    region = evaluate_profile_region((left, right), (clipped,))
    left_owner, right_owner = (
        locality_group_key(left.locality),
        locality_group_key(right.locality),
    )
    assert region.by_owner[left_owner][0].score == 0.0
    assert region.by_owner[right_owner][0].score == 0.0
    assert compare_owners(region, left_owner, right_owner).tied == ("clipped",)
    assert (
        region.by_owner[left_owner][0].rank == region.by_owner[right_owner][0].rank == 1
    )


def test_invalid_preference_regions_and_duplicate_owners_refuse() -> None:
    context = _context("one", 2, 1, 1)
    valid = _profile("valid", ScoringWeights(1.0, 0.0, 0.0, 0.0))
    with pytest.raises(ValueError, match="nonempty"):
        evaluate_profile_region((context,), ())
    with pytest.raises(ValueError, match="ownership"):
        evaluate_profile_region((context, context), (valid,))
    with pytest.raises(ValueError, match="unique"):
        evaluate_profile_region((context,), (valid, valid))
    with pytest.raises(ValueError, match="weights"):
        evaluate_profile_region(
            (context,), (_profile("invalid", ScoringWeights(-1.0, 2.0, 0.0, 0.0)),)
        )
    with pytest.raises(ValueError, match="policies"):
        evaluate_profile_region(
            (context,),
            (
                valid,
                replace(valid, profile_name="changed", max_missingness_penalty=0.9),
            ),
        )


def test_actual_score_rounding_produces_a_tie() -> None:
    left, right = _context("a", 2, 3, 1), _context("b", 3, 3, 1)
    profile = _profile("rounding", ScoringWeights(0.00001, 0.0, 0.0, 0.99999))
    left_score = score_candidate_site(left, profile=profile)
    right_score = score_candidate_site(right, profile=profile)
    assert left_score.evidence_density_signal != right_score.evidence_density_signal
    assert left_score.contextual_support_signal == right_score.contextual_support_signal
    assert left_score.missingness_penalty == right_score.missingness_penalty
    assert left_score.total_score == right_score.total_score != 0
    region = evaluate_profile_region((left, right), (profile,))
    pair = compare_owners(
        region, locality_group_key(left.locality), locality_group_key(right.locality)
    )
    assert pair.tied == ("rounding",)


def test_simplex_grid_enumerates_joint_profiles_without_claiming_continuity() -> None:
    from bijux_pollenomics.analysis.fieldwork.evidence_richness.decision_support.profile_region import (
        simplex_grid,
    )

    profiles = simplex_grid(resolve_ranking_profile("atlas_exploration"), divisions=2)
    assert len(profiles) == 10
    assert len({profile.profile_name for profile in profiles}) == 10
    assert all(
        sum(
            (
                profile.weights.evidence_density,
                profile.weights.chronology_alignment,
                profile.weights.species_diversity,
                profile.weights.contextual_support,
            )
        )
        == 1
        for profile in profiles
    )
    dense, contextual = _context("dense", 6, 1, 1), _context("contextual", 1, 10, 4)
    region = evaluate_profile_region((dense, contextual), profiles)
    pair = compare_owners(
        region,
        locality_group_key(dense.locality),
        locality_group_key(contextual.locality),
    )
    assert len(pair.left_ahead) + len(pair.right_ahead) + len(pair.tied) == 10
    assert pair.left_ahead and pair.right_ahead
    assert rank_extrema(region, locality_group_key(dense.locality))[0].rank == 1
    with pytest.raises(ValueError, match="divisions"):
        simplex_grid(profiles[0], divisions=True)
    with pytest.raises(ValueError, match="divisions"):
        simplex_grid(profiles[0], divisions=25)
