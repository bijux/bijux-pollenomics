"""Keep observed zeros separate from unavailable and unreported evidence."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.availability import (
    EvidenceStatus,
    SourceStatus,
    classify_observation,
    inclusion_adjusted_prevalence,
    observed_probabilities,
)


def test_missing_and_observed_states_are_distinct() -> None:
    assert len({s.value for s in EvidenceStatus}) == 6
    assert observed_probabilities(F(1, 2), F(1, 2), F(1)) == (F(1, 2), F(1, 4), F(1, 4))
    assert inclusion_adjusted_prevalence(1, 2, F(1, 2), F(1)) == F(1, 2)
    # Treating two missing records as zero changes the denominator from 2 to 4.
    assert F(1, 4) != F(1, 2)


def test_zero_support_refuses_prevalence() -> None:
    for inclusion, detection, examined in (
        (F(0), F(1), 2),
        (F(1), F(0), 2),
        (F(1), F(1), 0),
    ):
        with pytest.raises(ValueError, match="unidentified"):
            inclusion_adjusted_prevalence(0, examined, inclusion, detection)
    # Both detections can occur with probability 1/4 at π=1, d=1/2.
    assert inclusion_adjusted_prevalence(2, 2, F(1), F(1, 2)) == 1


def test_source_and_count_dispositions_are_not_coerced() -> None:
    missing = (
        SourceStatus.ABSENT,
        SourceStatus.UNAVAILABLE,
        SourceStatus.RESTRICTED,
    )
    assert tuple(
        classify_observation(x, taxon_reported=None, count=None) for x in missing
    ) == tuple(EvidenceStatus(x.value) for x in missing)
    available = SourceStatus.AVAILABLE
    assert (
        classify_observation(available, taxon_reported=False, count=None)
        is EvidenceStatus.UNREPORTED_TAXON
    )
    assert (
        classify_observation(available, taxon_reported=True, count=0)
        is EvidenceStatus.ZERO
    )
    assert (
        classify_observation(available, taxon_reported=True, count=1)
        is EvidenceStatus.POSITIVE
    )
    with pytest.raises(ValueError):
        classify_observation(SourceStatus.RESTRICTED, taxon_reported=True, count=0)
    with pytest.raises(ValueError):
        classify_observation(available, taxon_reported=True, count=True)
