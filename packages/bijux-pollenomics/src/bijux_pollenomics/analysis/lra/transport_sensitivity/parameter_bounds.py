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


@dataclass(frozen=True, slots=True)
class BaseTwoDecay:
    """The fixed mathematical toy K(v)=2**(-v/u), u=1 m/s, 0<=v<=u.

    This has no external callback, fitted coefficients or supplied derivative.
    Selecting it does not assert that any physical coefficient follows it.
    """


def certify_toy_log_sensitivity(model: object) -> FiniteSensitivity:
    """Evaluate the fixed toy's conditional certificate; refuse other models.

    Its exact mathematical derivative bound is derived in the companion text.
    Arbitrary coefficients and externally asserted derivative bounds are not
    supported, even when their endpoints match this toy.
    """
    if type(model) is not BaseTwoDecay:
        raise ValueError("coefficient or derivative bound is not supported")
    return finite_endpoint_bound(
        (
            Contribution(
                "synthetic-exponential", Fraction(1), Fraction(1, 2), Fraction(3, 4)
            ),
        )
    )


def synthetic_report() -> dict[str, str]:
    """Return an exact, reproducible report for the declared nonphysical toy."""
    result = certify_toy_log_sensitivity(BaseTwoDecay())
    return {
        "profile": "base-two-decay-on-unit-interval",
        "status": "synthetic_not_physical_qualification",
        "profile_status": "fixed_synthetic_model_not_inferred_from_endpoints",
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
