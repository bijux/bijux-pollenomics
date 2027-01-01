"""Finite-frame bounds when source inclusion may depend on site values."""

from fractions import Fraction


def target_mean_bounds(
    frame: tuple[str, ...], observations: tuple[tuple[str, Fraction], ...]
) -> tuple[Fraction, Fraction]:
    """Bound a unit-scaled finite-frame mean without a selection assumption.

    The complete physical-unit frame is declared by the caller. Each unknown
    value can independently attain any value in [0, 1]; dependencies or known
    values outside this product domain require a different feasible set.
    """
    if not isinstance(frame, tuple) or not isinstance(observations, tuple):
        raise ValueError("frame and observations must be tuples")
    if (
        not frame
        or any(type(x) is not str or not x or x != x.strip() for x in frame)
        or len(set(frame)) != len(frame)
    ):
        raise ValueError("a nonempty frame of unique physical units is required")
    names = tuple(name for name, _ in observations)
    if (
        any(type(name) is not str or name not in frame for name in names)
        or len(set(names)) != len(names)
        or any(type(x) is not Fraction or not 0 <= x <= 1 for _, x in observations)
    ):
        raise ValueError(
            "observations require unique frame members and exact unit values"
        )
    observed_sum = sum((value for _, value in observations), Fraction())
    missing = len(frame) - len(observations)
    return observed_sum / len(frame), (observed_sum + missing) / len(frame)


def inverse_inclusion_mean(
    frame: tuple[str, ...],
    observations: tuple[tuple[str, Fraction], ...],
    inclusion: tuple[tuple[str, Fraction], ...],
) -> Fraction:
    """Evaluate a design-weighted mean with externally supplied inclusion rates.

    All frame units require strictly positive first-order inclusion rates;
    rates must come from the actual selection design, not observed values alone.
    The random estimator is unbiased over that design, not necessarily for a
    particular realized sample. Higher-order rates are needed for uncertainty.
    """
    target_mean_bounds(frame, observations)
    if not isinstance(inclusion, tuple):
        raise ValueError("inclusion rates must be a tuple")
    names = tuple(name for name, _ in inclusion)
    if (
        len(names) != len(frame)
        or any(type(name) is not str or name not in frame for name in names)
        or len(set(names)) != len(names)
        or any(type(p) is not Fraction or not 0 < p <= 1 for _, p in inclusion)
    ):
        raise ValueError("positive exact inclusion rates for the entire frame required")
    rates = dict(inclusion)
    return sum((value / rates[name] for name, value in observations), Fraction()) / len(
        frame
    )
