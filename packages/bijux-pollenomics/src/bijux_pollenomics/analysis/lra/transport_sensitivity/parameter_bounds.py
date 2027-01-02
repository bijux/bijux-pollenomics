"""Exact finite controls for conditional transport sensitivity claims."""

from dataclasses import dataclass
from fractions import Fraction
import json


@dataclass(frozen=True, slots=True)
class Contribution:
    """One exact source contribution at two parameter values and its bound."""

    identity: str
    first: Fraction
    second: Fraction
    absolute_change_bound: Fraction


@dataclass(frozen=True, slots=True)
class FiniteSensitivity:
    """Exact total change and the sum of admitted component bounds."""

    change: Fraction
    absolute_change_bound: Fraction


def finite_endpoint_bound(terms: tuple[Contribution, ...]) -> FiniteSensitivity:
    """Check endpoint contributions against supplied exact component bounds.

    This establishes a finite arithmetic result only; it does not certify a
    derivative between endpoints or a continuous physical source integral.
    """
    if not terms or any(type(item) is not Contribution for item in terms):
        raise ValueError("nonempty exact contributions are required")
    seen: set[str] = set()
    for term in terms:
        if (
            not isinstance(term.identity, str)
            or not term.identity
            or term.identity != term.identity.strip()
            or term.identity in seen
            or any(
                type(value) is not Fraction
                for value in (term.first, term.second, term.absolute_change_bound)
            )
            or term.first < 0
            or term.second < 0
            or term.absolute_change_bound < 0
            or abs(term.second - term.first) > term.absolute_change_bound
        ):
            raise ValueError(
                "a contribution identity, positivity or endpoint bound differs"
            )
        seen.add(term.identity)
    return FiniteSensitivity(
        sum((term.second - term.first for term in terms), Fraction()),
        sum((term.absolute_change_bound for term in terms), Fraction()),
    )


def verify_exponential_toy(
    first: Fraction, second: Fraction, *, profile: str
) -> FiniteSensitivity:
    """Check endpoint consistency with a declared toy law ``K(v)=2**(-v)``.

    The real parameter is the dimensionless ratio v/(1 m/s), on [0,1]. The
    derivation in the companion document establishes the toy's logarithmic
    slope and derivative bound. These endpoint checks do not qualify any
    arbitrary function, empirical input, or physical parameter interval. The
    profile selects an assumption; matching endpoints cannot establish it or
    detect a different function with an interior zero.
    """
    if (
        profile != "base-two-decay-on-unit-interval"
        or type(first) is not Fraction
        or type(second) is not Fraction
        or first != 1
        or second != Fraction(1, 2)
    ):
        raise ValueError("endpoints or declared exponential toy profile differ")
    return finite_endpoint_bound(
        (Contribution("synthetic-exponential", first, second, Fraction(3, 4)),)
    )


def synthetic_report() -> dict[str, str]:
    """Return an exact, reproducible report for the declared nonphysical toy."""
    result = verify_exponential_toy(
        Fraction(1), Fraction(1, 2), profile="base-two-decay-on-unit-interval"
    )
    return {
        "profile": "base-two-decay-on-unit-interval",
        "status": "synthetic_not_physical_qualification",
        "profile_status": "caller_declared_not_inferred_from_endpoints",
        "speed_unit": "m/s",
        "speed_endpoints": "0,1",
        "coefficient_endpoints": "1,1/2",
        "log_derivative_bound": "ln(2) s/m",
        "component_derivative_bound": "3/4 s/m",
        "endpoint_change": str(result.change),
        "endpoint_change_bound": str(result.absolute_change_bound),
    }


if __name__ == "__main__":
    print(json.dumps(synthetic_report(), sort_keys=True))
