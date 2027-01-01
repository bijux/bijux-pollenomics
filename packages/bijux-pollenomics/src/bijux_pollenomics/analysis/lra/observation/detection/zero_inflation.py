"""Exact conditional identification for a zero-inflated two-trial count law."""

from fractions import Fraction


def _probability(value: Fraction) -> bool:
    return type(value) is Fraction and 0 <= value <= 1


def structural_fraction(zero_frequency: Fraction, detection: Fraction) -> Fraction:
    """Recover mixture fraction for one specified positive binomial rate.

    This conditions on the exact population zero frequency, not a finite-sample
    estimate. A zero detection rate provides no identification and is refused.
    """
    if not _probability(zero_frequency) or not _probability(detection) or not detection:
        raise ValueError("exact zero frequency and positive detection rate required")
    baseline_zero = (1 - detection) ** 2
    if zero_frequency < baseline_zero:
        raise ValueError("zero frequency incompatible with this rate")
    return (zero_frequency - baseline_zero) / (1 - baseline_zero)


def identify_two_trial_law(
    frequencies: tuple[Fraction, Fraction, Fraction],
) -> tuple[Fraction, Fraction] | None:
    """Identify (structural-zero fraction, rate) from the complete count law.

    None means the all-zero law: rate zero or mixture fraction one can produce
    it, so the parameters are not identified. Incompatible count laws are
    refused. The law assumes one common rate and a structural-zero mixture.
    """
    if len(frequencies) != 3 or any(not _probability(v) for v in frequencies):
        raise ValueError("three exact probabilities required")
    if sum(frequencies, Fraction()) != 1:
        raise ValueError("probabilities must sum to one")
    q0, q1, q2 = frequencies
    mean = q1 + 2 * q2
    if not mean:
        return None
    rate = 2 * q2 / mean
    if not rate:
        raise ValueError("count law incompatible with a common binomial rate")
    mixture = 1 - mean / (2 * rate)
    if not _probability(mixture) or q0 != mixture + (1 - mixture) * (1 - rate) ** 2:
        raise ValueError("count law incompatible with a common binomial mixture")
    return mixture, rate
