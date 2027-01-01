"""Finite sampled-observation control for hiatus and ecological absence."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class History:
    """Ecological signal and sediment availability on common time bins."""

    signal: tuple[Fraction, ...]
    deposited: tuple[bool, ...]


def observed_record(
    history: History, sampled: tuple[bool, ...]
) -> tuple[tuple[int, Fraction], ...]:
    """Project observed bins, refusing a sample from a nondeposited interval.

    The unit-interval signal is a synthetic quantity. A false `sampled` value
    denotes missing evidence, not a recorded zero.
    """
    if (
        not isinstance(history, History)
        or not isinstance(history.signal, tuple)
        or not isinstance(history.deposited, tuple)
        or not isinstance(sampled, tuple)
        or not history.signal
        or len(history.signal) != len(history.deposited)
        or len(history.signal) != len(sampled)
        or any(type(v) is not Fraction or not 0 <= v <= 1 for v in history.signal)
        or any(type(v) is not bool for v in history.deposited + sampled)
    ):
        raise ValueError("aligned finite signal, deposition and sampling axes required")
    if any(
        take and not present
        for take, present in zip(sampled, history.deposited, strict=True)
    ):
        raise ValueError("a sample cannot be taken from a nondeposited bin")
    return tuple(
        (i, value)
        for i, (value, take) in enumerate(zip(history.signal, sampled, strict=True))
        if take
    )
