"""Conditional settlement-density bounds on an explicit finite joint family."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class SettlementState:
    """A single-window intensity and its joint observation assumptions.

    Intensities are per square kilometre; ``site_intensity`` is the mean number
    of occupied-or-unoccupied candidate locations in the named time window.
    ``occupancy`` is the active fraction, and ``size`` is people per active
    settlement. The feature model uses one potential feature per person and
    an independent retention fraction; it is a stated synthetic mean model.
    """

    name: str
    window: str
    site_intensity: Fraction
    visibility: Fraction
    occupancy: Fraction
    size: Fraction
    preservation: Fraction

    def __post_init__(self) -> None:
        if (
            not isinstance(self.name, str)
            or not self.name.strip()
            or not isinstance(self.window, str)
            or not self.window.strip()
        ):
            raise ValueError("state and temporal support require nonempty identities")
        values = (
            self.site_intensity,
            self.visibility,
            self.occupancy,
            self.size,
            self.preservation,
        )
        if any(type(value) is not Fraction for value in values):
            raise ValueError("all model quantities must be exact fractions")
        if self.site_intensity < 0 or self.size <= 0:
            raise ValueError("site intensity must be nonnegative and size positive")
        if any(
            not 0 <= value <= 1
            for value in (self.visibility, self.occupancy, self.preservation)
        ):
            raise ValueError("visibility, occupancy and preservation must be fractions")

    @property
    def recorded_intensity(self) -> Fraction:
        """Expected recorded locations, not a cumulative discovery count."""
        return self.site_intensity * self.visibility

    @property
    def recorded_features(self) -> Fraction:
        """Expected retained features per square kilometre in the same window."""
        return self.recorded_intensity * self.occupancy * self.size * self.preservation

    @property
    def density(self) -> Fraction:
        """Mean people per square kilometre under this explicit state."""
        return self.site_intensity * self.occupancy * self.size


def feasible_densities(
    states: tuple[SettlementState, ...],
    *,
    window: str,
    recorded_intensity: Fraction,
    recorded_features: Fraction,
    visibility: Fraction | None = None,
    preservation: Fraction | None = None,
) -> tuple[SettlementState, ...]:
    """Return exactly the retained joint states matching the declared evidence.

    Calibration restrictions are independently supplied; no independence or
    extrapolation outside the finite candidate family is implied. Empty support
    is an error, not a zero-density estimate.
    """
    if (
        not isinstance(states, tuple)
        or not states
        or any(not isinstance(s, SettlementState) for s in states)
    ):
        raise ValueError("a nonempty finite family of settlement states is required")
    if len({s.name for s in states}) != len(states):
        raise ValueError("settlement state identities must be unique")
    if (
        not isinstance(window, str)
        or not window.strip()
        or type(recorded_intensity) is not Fraction
        or type(recorded_features) is not Fraction
    ):
        raise ValueError("temporal support and exact observed intensities are required")
    if recorded_intensity < 0 or recorded_features < 0:
        raise ValueError("observed intensities must be nonnegative")
    for value in (visibility, preservation):
        if value is not None and (type(value) is not Fraction or not 0 <= value <= 1):
            raise ValueError(
                "calibration must be an exact fraction between zero and one"
            )
    admitted = tuple(
        s
        for s in states
        if s.window == window
        and s.recorded_intensity == recorded_intensity
        and s.recorded_features == recorded_features
        and (visibility is None or s.visibility == visibility)
        and (preservation is None or s.preservation == preservation)
    )
    if not admitted:
        raise ValueError("no joint candidate satisfies the observation and support")
    return admitted


def density_bounds(states: tuple[SettlementState, ...]) -> tuple[Fraction, Fraction]:
    """Return attained endpoints for a nonempty, common-window finite family."""
    if (
        not isinstance(states, tuple)
        or not states
        or any(not isinstance(s, SettlementState) for s in states)
    ):
        raise ValueError("a nonempty finite family of settlement states is required")
    if len({state.window for state in states}) != 1:
        raise ValueError("density comparisons require common temporal support")
    values = tuple(state.density for state in states)
    return min(values), max(values)
