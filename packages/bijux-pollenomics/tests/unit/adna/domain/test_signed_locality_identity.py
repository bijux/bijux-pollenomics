"""Signed source coordinates remain distinct in aDNA locality selection."""

from dataclasses import replace

import pytest

from bijux_pollenomics.adna.domain.locality import (
    build_locality_identity,
    summarize_sample_localities,
)
from bijux_pollenomics.adna.workflow.runtime import (
    AdnaSampleQuery,
    sample_matches_query,
)

from .test_adna_temporal_query import _sample_with_interval


def identity(latitude: str, longitude: str):
    return build_locality_identity(
        species_name="Homo sapiens",
        source_family="AADR",
        locality_text="Site",
        political_entity="Sweden",
        latitude_text=latitude,
        longitude_text=longitude,
    )


def sample(name: str, latitude: str, longitude: str):
    original = _sample_with_interval(100, 200)
    return replace(
        original,
        identity=replace(original.identity, stable_token=name),
        locality_identity=identity(latitude, longitude),
        locality="Site",
        source_family="AADR",
        coordinates=replace(
            original.coordinates,
            latitude=float(latitude),
            longitude=float(longitude),
            latitude_text=latitude,
            longitude_text=longitude,
        ),
    )


@pytest.mark.parametrize(
    "left,right", [(("10", "20"), ("-10", "20")), (("10", "20"), ("10", "-20"))]
)
def test_coordinate_signs_select_only_the_matching_sample(left, right) -> None:
    first, second = sample("first", *left), sample("second", *right)
    assert first.locality_token != second.locality_token
    query = AdnaSampleQuery(locality_token=first.locality_token)
    assert sample_matches_query(first, query)
    assert not sample_matches_query(second, query)
    assert len(summarize_sample_localities([first, second])) == 2


def test_equivalent_decimal_spellings_and_signed_zero_share_identity() -> None:
    first, second = sample("first", "+10.00", "-0.0"), sample("second", "1e1", "+0")
    assert first.locality_token == second.locality_token
    assert (
        first.locality_identity.source_anchor_tokens
        != second.locality_identity.source_anchor_tokens
    )
    query = AdnaSampleQuery(locality_token=first.locality_token)
    assert all(sample_matches_query(row, query) for row in (first, second))
    result = summarize_sample_localities([second, first])
    assert len(result) == 1
    assert result[0].sample_count == 2
    assert result == summarize_sample_localities([first, second])


def test_legacy_token_is_not_an_ambiguous_alias() -> None:
    current = sample("first", "10", "-20")
    old = "homo_sapiens:aadr:sweden:site:10-20"
    assert not sample_matches_query(current, AdnaSampleQuery(locality_token=old))
    assert ":coordinate-v2:" in current.locality_token
