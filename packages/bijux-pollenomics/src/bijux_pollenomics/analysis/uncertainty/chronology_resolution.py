"""Exact controls for conditional chronology discrimination and misspecification."""

from fractions import Fraction


def equal_cost_testing_error(p: Fraction, q: Fraction) -> Fraction:
    """Bayes error for equal priors and a shared Bernoulli-pair observation."""
    if any(type(x) is not Fraction or not 0 <= x <= 1 for x in (p, q)):
        raise ValueError("probabilities must be exact fractions in [0, 1]")
    return (1 - abs(p - q)) / 2


def pseudo_true_posterior(blocks: int) -> Fraction:
    """Posterior of q=1/2 after 3m successes and m failures, equal priors."""
    if type(blocks) is not int or blocks < 0:
        raise ValueError("blocks must be a nonnegative integer")
    likelihood_ratio_numerator = 16**blocks
    likelihood_ratio_denominator = 3**blocks
    return Fraction(
        likelihood_ratio_numerator,
        likelihood_ratio_numerator + likelihood_ratio_denominator,
    )
