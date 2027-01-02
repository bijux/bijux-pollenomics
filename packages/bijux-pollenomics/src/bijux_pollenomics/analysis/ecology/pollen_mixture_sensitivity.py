"""Finite joint contemporary and contaminant pollen sensitivity scenarios."""

from dataclasses import dataclass
from fractions import Fraction

Q = Fraction


@dataclass(frozen=True)
class Mixture:
    """One paired sediment observation and source-composition hypothesis."""

    sediment_bp: Q
    contaminant_bp: Q
    contaminant_fraction: Q
    contemporary_cereal: Q
    contaminant_cereal: Q


@dataclass(frozen=True)
class MixtureBounds:
    """Feasible joint scenario indices and attaining contemporary extrema."""

    feasible: tuple[int, ...]
    lower: Q
    upper: Q
    lower_witness: int
    upper_witness: int


def mixture_bounds(
    observed_cereal: Q,
    scenarios: tuple[Mixture, ...],
    *,
    source: str,
    max_fraction: Q,
) -> MixtureBounds | None:
    """Enumerate the stated joint family; None denotes no compatible scenario."""
    if (
        type(observed_cereal) is not Q
        or not 0 <= observed_cereal <= 1
        or type(max_fraction) is not Q
        or not 0 <= max_fraction <= 1
        or source not in {"older_redeposition", "modern_intrusion"}
        or not isinstance(scenarios, tuple)
        or not scenarios
    ):
        raise ValueError("exact observation, source type and nonempty family required")
    for item in scenarios:
        if not isinstance(item, Mixture) or any(
            type(v) is not Q
            for v in (
                item.sediment_bp,
                item.contaminant_bp,
                item.contaminant_fraction,
                item.contemporary_cereal,
                item.contaminant_cereal,
            )
        ):
            raise ValueError("each joint scenario requires exact values")
        if (
            min(item.sediment_bp, item.contaminant_bp) < 0
            or not all(
                0 <= v <= 1
                for v in (
                    item.contaminant_fraction,
                    item.contemporary_cereal,
                    item.contaminant_cereal,
                )
            )
            or (
                source == "older_redeposition"
                and item.contaminant_bp <= item.sediment_bp
            )
            or (
                source == "modern_intrusion" and item.contaminant_bp >= item.sediment_bp
            )
        ):
            raise ValueError(
                "scenario violates composition or declared source chronology"
            )
    feasible = tuple(
        i
        for i, item in enumerate(scenarios)
        if item.contaminant_fraction <= max_fraction
        and (1 - item.contaminant_fraction) * item.contemporary_cereal
        + item.contaminant_fraction * item.contaminant_cereal
        == observed_cereal
    )
    if not feasible:
        return None
    low_index = min(feasible, key=lambda i: scenarios[i].contemporary_cereal)
    high_index = max(feasible, key=lambda i: scenarios[i].contemporary_cereal)
    return MixtureBounds(
        feasible,
        scenarios[low_index].contemporary_cereal,
        scenarios[high_index].contemporary_cereal,
        low_index,
        high_index,
    )
