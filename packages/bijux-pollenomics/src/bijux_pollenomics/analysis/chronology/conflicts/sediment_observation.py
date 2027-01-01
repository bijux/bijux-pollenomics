"""Finite sediment and ecological histories under an explicit sampling operator."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class SedimentHistory:
    """One joint deposition and ecological signal on the same ordered time axis."""

    times: tuple[int, ...]
    deposited: tuple[bool, ...]
    signal: tuple[Fraction, ...]


def sampled_pollen(
    history: SedimentHistory, sampled_times: tuple[int, ...]
) -> tuple[tuple[int, Fraction], ...]:
    """Return signal only where material was deposited and explicitly sampled.

    A missing sediment observation is not an observed ecological zero. This
    identity response is a declared synthetic model, not a source calibration.
    """
    if (
        not history.times
        or len(history.times) != len(history.deposited)
        or len(history.times) != len(history.signal)
        or any(type(t) is not int for t in history.times)
        or tuple(sorted(set(history.times))) != history.times
        or any(type(value) is not bool for value in history.deposited)
        or any(type(value) is not Fraction or value < 0 for value in history.signal)
        or any(type(t) is not int for t in sampled_times)
        or len(set(sampled_times)) != len(sampled_times)
        or not set(sampled_times) <= set(history.times)
    ):
        raise ValueError(
            "a unique common time axis and qualified sampled times are required"
        )
    selected = set(sampled_times)
    return tuple(
        (t, value)
        for t, present, value in zip(
            history.times, history.deposited, history.signal, strict=True
        )
        if present and t in selected
    )
