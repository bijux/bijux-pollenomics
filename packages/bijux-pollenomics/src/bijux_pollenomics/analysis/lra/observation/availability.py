"""Keep unavailable records and observed counts distinct in finite models."""

from __future__ import annotations

from enum import Enum
from fractions import Fraction


class SourceStatus(str, Enum):
    """Availability of a source before inspecting taxon fields."""

    AVAILABLE = "available"
    ABSENT = "absent_source"
    UNAVAILABLE = "unavailable"
    RESTRICTED = "restricted"


class EvidenceStatus(str, Enum):
    """Source disposition before any ecological interpretation."""

    ABSENT_SOURCE = "absent_source"
    UNAVAILABLE = "unavailable"
    RESTRICTED = "restricted"
    UNREPORTED_TAXON = "unreported_taxon"
    ZERO = "observed_zero"
    POSITIVE = "observed_positive"


def classify_observation(
    source: SourceStatus, *, taxon_reported: bool | None, count: int | None
) -> EvidenceStatus:
    """Separate source disposition, taxon reporting and measured grain counts."""
    if not isinstance(source, SourceStatus):
        raise ValueError("A declared source status is required")
    if source is not SourceStatus.AVAILABLE:
        if taxon_reported is not None or count is not None:
            raise ValueError("Unavailable sources cannot provide observed taxon counts")
        return EvidenceStatus(source.value)
    if taxon_reported is False and count is None:
        return EvidenceStatus.UNREPORTED_TAXON
    if (
        taxon_reported is not True
        or isinstance(count, bool)
        or not isinstance(count, int)
        or count < 0
    ):
        raise ValueError("Reported taxa require a nonnegative integer grain count")
    return EvidenceStatus.ZERO if count == 0 else EvidenceStatus.POSITIVE


def inclusion_adjusted_prevalence(
    detected: int, examined: int, inclusion: Fraction, detection: Fraction
) -> Fraction:
    """Estimate prevalence from available records under a declared MCAR model.

    Detection has no false positives and is constant conditional on presence.
    No estimate is returned for zero record inclusion or zero detection.
    """
    if (
        any(isinstance(v, bool) or not isinstance(v, int) for v in (detected, examined))
        or not 0 <= detected <= examined
    ):
        raise ValueError(
            "Counts must be nonnegative integers with detected <= examined"
        )
    if any(
        not isinstance(p, Fraction) or not 0 <= p <= 1 for p in (inclusion, detection)
    ):
        raise ValueError("Probabilities must be exact fractions in [0, 1]")
    if inclusion == 0 or detection == 0 or examined == 0:
        raise ValueError(
            "Prevalence is unidentified without record inclusion and detection"
        )
    # The constrained binomial MLE may lie at π=1 even when the observed
    # fraction exceeds d; sampling variation does not make that outcome impossible.
    return min(Fraction(1), Fraction(detected, examined) / detection)


def observed_probabilities(
    prevalence: Fraction, inclusion: Fraction, detection: Fraction
) -> tuple[Fraction, Fraction, Fraction]:
    """P(missing), P(observed zero), P(observed positive) under MCAR."""
    if any(
        not isinstance(p, Fraction) or not 0 <= p <= 1
        for p in (prevalence, inclusion, detection)
    ):
        raise ValueError("Probabilities must be exact fractions in [0, 1]")
    return (
        1 - inclusion,
        inclusion * (1 - prevalence * detection),
        inclusion * prevalence * detection,
    )
