"""Counts used by the ranker follow the represented sample and context owners."""

from dataclasses import replace

import pytest

from bijux_pollenomics.analysis.fieldwork.ranking import rank_localities

from .ranking_examples import _locality, _point


def test_rank_is_invariant_to_repeated_locality_and_context_rows() -> None:
    one = _locality("A", 55, 14, sample_count=1)
    two = _locality("B", 55, 14, sample_count=2)
    point = _point("native:25", 55, 14)
    reference = rank_localities([one, two], [point])
    replay = rank_localities([two, one, one], [point] * 8)
    assert replay == reference
    assert replay[0].locality == "B"
    assert {row.nearby_context_points for row in replay} == {1}
    assert {row.direct_sample_count for row in replay} == {1, 2}


def test_distinct_sample_namespaces_and_context_ids_survive_at_one_location() -> None:
    first = _locality("A", 55, 14, sample_count=1)
    second = replace(first, sample_namespace="separate:archive")
    third = replace(first, source_releases=("another-release",), sample_chronologies=())
    same_location = [_point("native:25", 55, 14), _point("native:26", 55, 14)]
    (row,) = rank_localities([first, second, third], same_location)
    assert row.direct_sample_count == 3
    assert row.nearby_context_points == 2


def test_context_owners_distinguish_source_epochs_at_one_location() -> None:
    locality = _locality("A", 55, 14)
    first = replace(
        _point("native:25", 55, 14),
        source_record={"source_release": "release-a", "source_build_id": "build-a"},
    )
    assert first.source_record is not None
    second = replace(
        first, source_record={**first.source_record, "source_build_id": "build-b"}
    )
    third = replace(
        first, source_record={**first.source_record, "source_release": "release-b"}
    )
    expected = rank_localities([locality], [first, second, third])
    assert rank_localities([locality], [third, second, first, second]) == expected
    assert expected[0].nearby_context_points == 3


def test_conflicting_context_owner_is_refused_in_either_order() -> None:
    locality = _locality("A", 55, 14)
    point = _point("native:25", 55, 14)
    moved = replace(point, latitude=56)
    for points in ([point, moved], [moved, point]):
        with pytest.raises(ValueError, match="Conflicting ranking context"):
            rank_localities([locality], points)
    with pytest.raises(ValueError, match="requires a source"):
        rank_localities([locality], [replace(point, record_id="")])


def test_overlapping_locality_owners_require_an_unambiguous_summary() -> None:
    one = _locality("A", 55, 14, sample_count=1)
    two = _locality("A", 55, 14, sample_count=2)
    for localities in ([one, two], [two, one]):
        with pytest.raises(ValueError, match="Overlapping source-owned samples"):
            rank_localities(localities, [])
    with pytest.raises(ValueError, match="source-owned sample"):
        rank_localities([replace(one, sample_namespace="")], [])
