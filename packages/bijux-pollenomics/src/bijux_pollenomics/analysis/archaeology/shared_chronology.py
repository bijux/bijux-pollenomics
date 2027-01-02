"""Finite paired chronology scenarios for settlement and pollen events."""

from dataclasses import dataclass
from fractions import Fraction

Q = Fraction
Interval = tuple[Q, Q]


@dataclass(frozen=True)
class JointHistory:
    """Complete synthetic events and one shared chronology/calibration state."""

    identity: str
    calibration: str
    climate: Q
    settlement: Q
    pollen: Q
    shared_offset: Q


def common_forcing_history(
    identity: str,
    calibration: str,
    climate: Q,
    settlement_delay: Q,
    pollen_delay: Q,
    shared_offset: Q,
) -> JointHistory:
    """Construct both events as separate deterministic responses to climate."""
    if (
        any(
            type(value) is not Q
            for value in (climate, settlement_delay, pollen_delay, shared_offset)
        )
        or settlement_delay < 0
        or pollen_delay < 0
    ):
        raise ValueError("nonnegative exact response delays are required")
    return JointHistory(
        identity,
        calibration,
        climate,
        climate + settlement_delay,
        climate + pollen_delay,
        shared_offset,
    )


def sequence_witnesses(
    histories: tuple[JointHistory, ...],
    settlement_support: Interval,
    pollen_support: Interval,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return observation-compatible histories and those with settlement first.

    Times are on one forward calendar axis. The shared offset applies once to
    each dated proxy; the calibration label belongs to the whole history. A
    finite roster with no matching history is a conditional model conflict.
    """
    if not isinstance(histories, tuple) or not histories:
        raise ValueError("a nonempty finite joint history family is required")
    for bounds in (settlement_support, pollen_support):
        if (
            not isinstance(bounds, tuple)
            or len(bounds) != 2
            or any(type(value) is not Q for value in bounds)
            or bounds[0] > bounds[1]
        ):
            raise ValueError("ordered exact date support is required")
    if any(
        not isinstance(h, JointHistory)
        or not isinstance(h.identity, str)
        or not h.identity.strip()
        or not isinstance(h.calibration, str)
        or not h.calibration.strip()
        or any(
            type(value) is not Q
            for value in (h.climate, h.settlement, h.pollen, h.shared_offset)
        )
        for h in histories
    ) or len({h.identity for h in histories}) != len(histories):
        raise ValueError(
            "unique joint histories with exact dates and calibration required"
        )
    retained = tuple(
        h
        for h in histories
        if settlement_support[0]
        <= h.settlement + h.shared_offset
        <= settlement_support[1]
        and pollen_support[0] <= h.pollen + h.shared_offset <= pollen_support[1]
    )
    return tuple(h.identity for h in retained), tuple(
        h.identity for h in retained if h.settlement <= h.pollen
    )
