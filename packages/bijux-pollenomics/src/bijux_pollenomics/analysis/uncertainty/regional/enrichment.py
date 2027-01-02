"""Exact contrasts over retained joint local and regional cover states."""

from dataclasses import dataclass
from fractions import Fraction

Q = Fraction


@dataclass(frozen=True)
class State:
    """Paired cover fractions with a shared calibration identity."""

    identity: str
    calibration: str
    local: Q
    regional: Q


def paired_bounds(states: tuple[State, ...]) -> dict[str, object]:
    """Return extrema with simultaneous witnesses over a finite feasible family.

    Ratios are unavailable when any admitted denominator is zero; the
    difference remains defined. These bounds are sharp only over this roster.
    """
    if not isinstance(states, tuple) or not states:
        raise ValueError("a nonempty finite joint family is required")
    if any(
        not isinstance(s, State)
        or not isinstance(s.identity, str)
        or not s.identity.strip()
        or not isinstance(s.calibration, str)
        or not s.calibration.strip()
        or type(s.local) is not Q
        or type(s.regional) is not Q
        or not 0 <= s.local <= 1
        or not 0 <= s.regional <= 1
        for s in states
    ):
        raise ValueError("identified joint states and exact cover fractions required")
    if len({s.identity for s in states}) != len(states):
        raise ValueError("joint state identities must be unique")
    ordered_difference = sorted((s.local - s.regional, s.identity) for s in states)
    ratio = None
    classification = "undefined"
    if all(s.regional > 0 for s in states):
        ordered_ratio = sorted((s.local / s.regional, s.identity) for s in states)
        ratio = (ordered_ratio[0], ordered_ratio[-1])
        low, high = ordered_ratio[0][0], ordered_ratio[-1][0]
        if low > 1:
            classification = "always_above_one"
        elif high < 1:
            classification = "always_below_one"
        elif low == high == 1:
            classification = "always_equal_one"
        elif low == 1:
            classification = "above_or_equal_one"
        elif high == 1:
            classification = "below_or_equal_one"
        else:
            classification = "crossing_one"
    return {
        "difference": (ordered_difference[0], ordered_difference[-1]),
        "ratio": ratio,
        "classification": classification,
    }


def cover_fraction(vegetated_area: Q, terrestrial_area: Q) -> Q:
    """Compute cover on a positive physical denominator in common area units."""
    if (
        type(vegetated_area) is not Q
        or type(terrestrial_area) is not Q
        or terrestrial_area <= 0
        or not 0 <= vegetated_area <= terrestrial_area
    ):
        raise ValueError(
            "positive terrestrial area and feasible vegetated area required"
        )
    return vegetated_area / terrestrial_area


def joint_response_state(
    identity: str,
    calibration_id: str,
    baseline: Q,
    local: Q,
    regional: Q,
    observed_local: Q,
    observed_regional: Q,
) -> State:
    """Admit one synthetic paired state under a single positive baseline.

    The declared binary response is F(c; t) = c/(c+t), not an assertion
    about a physical pollen model. Both observation axes share the same t.
    """
    if (
        type(baseline) is not Q
        or baseline <= 0
        or type(observed_local) is not Q
        or type(observed_regional) is not Q
        or not 0 <= observed_local <= 1
        or not 0 <= observed_regional <= 1
    ):
        raise ValueError(
            "positive exact calibration and normalized observations required"
        )
    state = State(identity, calibration_id, local, regional)
    paired_bounds((state,))
    if (
        local / (local + baseline) != observed_local
        or regional / (regional + baseline) != observed_regional
    ):
        raise ValueError("paired observations do not fit the shared calibration")
    return state
