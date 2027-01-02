"""Independently verify finite exact certificates for constant-source dynamics."""

from fractions import Fraction
from typing import Protocol

Interval = tuple[Fraction, Fraction]


class Certificate(Protocol):
    """Only the serialized mathematical claims needed by the verifier."""

    @property
    def time_parts(self) -> tuple[Interval, ...]: ...

    @property
    def outer_parts(self) -> tuple[Interval, ...]: ...

    @property
    def observation(self) -> Interval: ...

    @property
    def disposition(self) -> str: ...


def _valid(value: object, *, nonnegative: bool = False) -> bool:
    return (
        isinstance(value, tuple)
        and len(value) == 2
        and all(type(x) is Fraction for x in value)
        and value[0] <= value[1]
        and (not nonnegative or value[0] >= 0)
    )


def verify_reachability(
    initial: Interval,
    source: Interval,
    time: Interval,
    observation: Interval,
    certificate: Certificate,
) -> bool:
    """Check partition, endpoint enclosures and any strict exclusion claim.

    For this nonnegative constant-source ODE, all extrema over each box occur
    at its corners. This verifier does not call the enclosure producer and
    accepts conservative outer bounds of any width.
    """
    if not all(_valid(value, nonnegative=True) for value in (initial, source, time)):
        return False
    if not _valid(observation) or certificate.observation != observation:
        return False
    parts, outer = certificate.time_parts, certificate.outer_parts
    if (
        not isinstance(parts, tuple)
        or not isinstance(outer, tuple)
        or not parts
        or len(parts) != len(outer)
        or not all(_valid(part, nonnegative=True) for part in parts)
        or not all(_valid(bound) for bound in outer)
        or parts[0][0] != time[0]
        or parts[-1][1] != time[1]
        or any(parts[i][1] != parts[i + 1][0] for i in range(len(parts) - 1))
    ):
        return False
    for part, bound in zip(parts, outer, strict=True):
        corners = tuple(x + rate * t for x in initial for rate in source for t in part)
        if bound[0] > min(corners) or bound[1] < max(corners):
            return False
    if certificate.disposition == "unresolved":
        return True
    if certificate.disposition != "excluded":
        return False
    return all(
        bound[1] < observation[0] or bound[0] > observation[1] for bound in outer
    )
