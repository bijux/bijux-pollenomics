"""A finite shared-input likelihood control, not a model of land-use scenarios.

Let H be binary and X be a binary measurement with P(X=1|H=1)=3/4
and P(X=1|H=0)=1/4. Two reports deterministically copy X. A mistaken
model treats the reports as conditionally independent measurements with the
same marginals. The correct model integrates the one shared X only once.
"""

from fractions import Fraction


def reported_pair_likelihood(*, probability: Fraction, independent: bool) -> Fraction:
    """Return P(report 1 = 1, report 2 = 1) in the declared finite model."""
    if not isinstance(independent, bool):
        raise TypeError("independent must be a bool")
    if not isinstance(probability, Fraction) or not 0 <= probability <= 1:
        raise ValueError("probability must be a Fraction in [0, 1]")
    return probability**2 if independent else probability
