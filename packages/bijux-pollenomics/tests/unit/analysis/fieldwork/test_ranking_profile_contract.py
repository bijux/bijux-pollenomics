"""Profile declarations and owner-preserving sensitivity joins."""

from __future__ import annotations

from dataclasses import replace
from itertools import permutations
from typing import Any, NoReturn, cast

import pytest

from bijux_pollenomics.analysis.fieldwork import ranking
from bijux_pollenomics.analysis.propagation.candidates import (
    CandidateSiteContext,
    CandidateSiteScore,
)

from .ranking_examples import _locality


@pytest.mark.parametrize(
    "baseline, profiles, reason",
    [
        ("atlas_exploration", (), "At least one"),
        ("atlas_exploration", ("atlas_exploration", "atlas_exploration"), "unique"),
        ("atlas_exploration", ("unknown",), "Unsupported"),
        ("unknown", ("atlas_exploration",), "Unsupported"),
        ("atlas_exploration", ("fieldwork_triage",), "baseline"),
    ],
)
def test_invalid_profile_declarations_refuse_before_context_building(
    monkeypatch: pytest.MonkeyPatch,
    baseline: str,
    profiles: tuple[str, ...],
    reason: str,
) -> None:
    def unexpected(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("Context building must follow profile validation")

    monkeypatch.setattr(ranking, "_build_grouped_contexts", unexpected)
    with pytest.raises(ValueError, match=reason):
        ranking.build_ranking_sensitivity_report(
            (), (), baseline_profile_name=baseline, compared_profiles=profiles
        )


def test_profile_order_is_preserved_with_a_nondefault_baseline() -> None:
    profiles = ("fieldwork_triage", "atlas_exploration")
    result = ranking.build_ranking_sensitivity_report(
        (), (), baseline_profile_name="fieldwork_triage", compared_profiles=profiles
    )
    assert result.compared_profiles == profiles
    assert result.baseline_profile == "fieldwork_triage"


@pytest.mark.parametrize("mutation", ["duplicate", "missing", "foreign", "profile"])
@pytest.mark.parametrize("target", ["atlas_exploration", "fieldwork_triage"])
def test_profile_population_must_match_declared_context_owners(
    monkeypatch: pytest.MonkeyPatch, mutation: str, target: str
) -> None:
    localities = (_locality("A", 59, 18), _locality("B", 60, 19))
    original = ranking._rank_contexts

    def changed(
        contexts: tuple[CandidateSiteContext, ...], *, profile_name: str
    ) -> list[CandidateSiteScore]:
        scores = original(contexts, profile_name=profile_name)
        if profile_name != target:
            return scores
        if mutation == "duplicate":
            return [scores[0], scores[0]]
        if mutation == "missing":
            return scores[:1]
        if mutation == "foreign":
            return [scores[0], replace(scores[1], locality_group_key=("foreign",))]
        return [scores[0], replace(scores[1], profile_name="unknown")]

    monkeypatch.setattr(ranking, "_rank_contexts", changed)
    with pytest.raises(ValueError, match="owner|profile"):
        ranking.build_ranking_sensitivity_report(localities, ())


def test_indexed_join_matches_ordered_scan_for_every_three_owner_permutation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    localities = tuple(_locality(name, 59 + i, 18) for i, name in enumerate("ABC"))
    # These explicit score states exercise the join, not the scientific scoring rule.
    baseline = [
        replace(score, ranking_status=status, sampling_recommendation_ready=index == 0)
        for index, (score, status) in enumerate(
            zip(
                ranking.rank_localities(localities, ()),
                ("ranked", "downgraded", "refused"),
                strict=True,
            )
        )
    ]
    profiles = ("atlas_exploration", "fieldwork_triage")
    for first in permutations(baseline):
        for second in permutations(baseline):
            ordered = {
                profiles[0]: [
                    replace(score, profile_name=profiles[0]) for score in first
                ],
                profiles[1]: [
                    replace(score, profile_name=profiles[1]) for score in second
                ],
            }
            monkeypatch.setattr(
                ranking,
                "_rank_contexts",
                lambda contexts, *, profile_name, ordered=ordered: ordered[
                    profile_name
                ],
            )
            report = ranking.build_ranking_sensitivity_report(
                localities, (), compared_profiles=profiles
            )
            for baseline_rank, row in enumerate(report.rows, 1):
                expected_ranks = {}
                expected_statuses = {}
                expected_ready = []
                for name in profiles:
                    for rank, score in enumerate(ordered[name], 1):
                        if score.locality_group_key == row.locality_group_key:
                            expected_ranks[name] = rank
                            expected_statuses[name] = score.ranking_status
                            if score.sampling_recommendation_ready:
                                expected_ready.append(name)
                            break
                assert row.profile_ranks == expected_ranks
                assert row.profile_statuses == expected_statuses
                assert row.recommendation_ready_profiles == tuple(
                    sorted(expected_ready)
                )
                assert row.max_rank_shift == max(
                    abs(baseline_rank - rank) for rank in expected_ranks.values()
                )


@pytest.mark.parametrize("size", [8, 32, 128])
def test_post_sort_owner_reads_are_linear_in_profile_populations(
    monkeypatch: pytest.MonkeyPatch, size: int
) -> None:
    localities = tuple(_locality(f"L{i}", 59, 18, token=str(i)) for i in range(size))
    original = ranking._rank_contexts
    reads = 0

    class CountedScore:
        def __init__(self, score: CandidateSiteScore) -> None:
            self.score = score

        @property
        def locality_group_key(self) -> tuple[str, ...]:
            nonlocal reads
            reads += 1
            return self.score.locality_group_key

        def __getattr__(self, name: str) -> Any:
            return getattr(self.score, name)

    def counted(
        contexts: tuple[CandidateSiteContext, ...], *, profile_name: str
    ) -> list[CandidateSiteScore]:
        return [
            cast(CandidateSiteScore, CountedScore(score))
            for score in original(contexts, profile_name=profile_name)
        ]

    monkeypatch.setattr(ranking, "_rank_contexts", counted)
    report = ranking.build_ranking_sensitivity_report(localities, ())
    assert len(report.rows) == size
    assert reads <= (len(report.compared_profiles) + 2) * size
