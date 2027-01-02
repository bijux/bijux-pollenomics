"""Independently re-evaluate finite basin-exclusion certificates."""

from fractions import Fraction
from itertools import combinations
from math import comb

from .model import Certificate, ExclusionResult, Observation, State, _validate


def check(
    observations: tuple[Observation, ...],
    states: tuple[State, ...],
    certificate: Certificate,
) -> bool:
    """Check complete subset/state coverage, per-row minima and witnesses."""
    if (
        type(certificate) is not Certificate
        or type(certificate.subset_count) is not int
        or type(certificate.candidate_pairs) is not int
        or type(certificate.results) is not tuple
        or (
            certificate.minimum is not None
            and type(certificate.minimum) is not Fraction
        )
        or any(
            type(row) is not ExclusionResult
            or (row.minimum is not None and type(row.minimum) is not Fraction)
            for row in certificate.results
        )
    ):
        return False
    try:
        _validate(observations, states, certificate.max_excluded)
        basins = sorted({record.basin for record in observations})
        size = sum(
            comb(len(basins), n)
            for n in range(min(certificate.max_excluded, len(basins)) + 1)
        )
        if (
            size * len(states) > 1_000_000
            or certificate.subset_count != size
            or certificate.candidate_pairs != size * len(states)
        ):
            return False
        allowed = [
            tuple(x)
            for n in range(min(certificate.max_excluded, len(basins)) + 1)
            for x in combinations(basins, n)
        ]
        if tuple(row.excluded for row in certificate.results) != tuple(allowed):
            return False
        accepted: list[tuple[Fraction, tuple[str, ...], str]] = []
        missing = False
        for excluded, result in zip(allowed, certificate.results, strict=True):
            kept = [row for row in observations if row.basin not in excluded]
            if not kept:
                if (
                    result.status,
                    result.compatible,
                    result.minimum,
                    result.witness,
                ) != ("no_retained_evidence", (), None, None):
                    return False
                missing = True
                continue
            scores = []
            for state in states:
                predictions = dict(state.predictions)
                if all(
                    obs.lower <= predictions[obs.identity] <= obs.upper for obs in kept
                ):
                    scores.append((state.after - state.before, state.identity))
            scores.sort()
            if not scores:
                if (
                    result.status,
                    result.compatible,
                    result.minimum,
                    result.witness,
                ) != ("conflict", (), None, None):
                    return False
                continue
            score, state_id = scores[0]
            if (result.status, result.compatible, result.minimum, result.witness) != (
                "supported",
                tuple(sorted(name for _, name in scores)),
                score,
                state_id,
            ):
                return False
            accepted.append((score, excluded, state_id))
        if missing:
            return (
                certificate.status,
                certificate.minimum,
                certificate.witness_excluded,
                certificate.witness_state,
            ) == ("unresolved", None, None, None)
        if not accepted:
            return (
                certificate.status,
                certificate.minimum,
                certificate.witness_excluded,
                certificate.witness_state,
            ) == ("conflict", None, None, None)
        minimum, excluded, witness = min(accepted)
        return (
            certificate.status,
            certificate.minimum,
            certificate.witness_excluded,
            certificate.witness_state,
        ) == ("bounded", minimum, excluded, witness)
    except (TypeError, ValueError, AttributeError, KeyError):
        return False
