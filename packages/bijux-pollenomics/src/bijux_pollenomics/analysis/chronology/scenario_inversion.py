"""Compare finite chronology averaging with an explicitly supplied inverse."""

from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
import math


@dataclass(frozen=True, slots=True)
class CountSample:
    """One source-owned synthetic or qualified observation on a fixed taxon axis."""

    identity: str
    source: str
    counts: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class ChronologyScenario:
    """One complete sample-to-window assignment and its declared probability."""

    identity: str
    probability: Fraction
    assignments: tuple[tuple[str, str], ...]


def _identity(value: object) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("identities must be nonempty canonical strings")
    return value


def compare_chronology_orders(
    samples: tuple[CountSample, ...],
    scenarios: tuple[ChronologyScenario, ...],
    *,
    taxon_axis: tuple[str, ...],
    source: str,
    window: str,
    inverse: Callable[[tuple[float, ...]], tuple[float, ...]],
) -> dict[str, object]:
    """Compare two declared estimands without renormalizing refused scenarios.

    Counts are pooled within the target window of each complete realization,
    then normalized by that realization's actual count total. Averaging those
    proportions before inversion is distinct from averaging their inversions.
    This verifies no chronology, physical model, source permission or law.
    """
    _identity(source)
    _identity(window)
    if not taxon_axis or len(set(taxon_axis)) != len(taxon_axis):
        raise ValueError("a nonempty distinct taxon axis is required")
    for taxon in taxon_axis:
        _identity(taxon)
    if not samples or any(type(sample) is not CountSample for sample in samples):
        raise ValueError("named source samples are required")
    sample_map: dict[str, CountSample] = {}
    for sample in samples:
        identity = _identity(sample.identity)
        if (
            identity in sample_map
            or sample.source != source
            or len(sample.counts) != len(taxon_axis)
            or any(type(value) is not int or value < 0 for value in sample.counts)
            or sum(sample.counts) <= 0
        ):
            raise ValueError("sample ownership, axis or count denominator differs")
        sample_map[identity] = sample
    if not scenarios or any(
        type(state) is not ChronologyScenario for state in scenarios
    ):
        raise ValueError("a finite chronology law is required")
    if (
        len({_identity(state.identity) for state in scenarios}) != len(scenarios)
        or any(
            type(state.probability) is not Fraction or not 0 <= state.probability <= 1
            for state in scenarios
        )
        or sum((state.probability for state in scenarios), Fraction()) != 1
    ):
        raise ValueError(
            "distinct states with normalized exact probabilities are required"
        )
    prepared: list[tuple[ChronologyScenario, tuple[Fraction, ...], int]] = []
    refused: list[dict[str, object]] = []
    for state in sorted(scenarios, key=lambda item: item.identity):
        assignments = dict(state.assignments)
        if len(assignments) != len(state.assignments) or set(assignments) != set(
            sample_map
        ):
            raise ValueError("each realization must assign every sample exactly once")
        for destination in assignments.values():
            _identity(destination)
        chosen = [
            sample_map[key] for key in sorted(assignments) if assignments[key] == window
        ]
        total = sum(sum(sample.counts) for sample in chosen)
        if total == 0:
            refused.append(
                {
                    "scenario": state.identity,
                    "probability": state.probability,
                    "reason": "no_target_samples",
                }
            )
            continue
        pooled = tuple(
            sum(sample.counts[i] for sample in chosen) for i in range(len(taxon_axis))
        )
        prepared.append(
            (state, tuple(Fraction(value, total) for value in pooled), total)
        )
    outcomes: list[tuple[ChronologyScenario, tuple[float, ...], int]] = []
    for state, composition, total in prepared:
        try:
            value = inverse(tuple(float(item) for item in composition))
        except ValueError as error:
            refused.append(
                {
                    "scenario": state.identity,
                    "probability": state.probability,
                    "reason": "inverse_refused",
                    "detail": str(error),
                }
            )
            continue
        if (
            not isinstance(value, tuple)
            or not value
            or any(type(item) is not float or not math.isfinite(item) for item in value)
        ):
            refused.append(
                {
                    "scenario": state.identity,
                    "probability": state.probability,
                    "reason": "nonfinite_inverse",
                }
            )
            continue
        outcomes.append((state, value, total))
    refused_ids = {row["scenario"] for row in refused}
    refused_mass = sum(
        (state.probability for state in scenarios if state.identity in refused_ids),
        Fraction(),
    )
    scenario_inputs = tuple(
        (state.identity, state.probability, total, composition)
        for state, composition, total in prepared
    )
    scenario_outcomes = tuple(
        (state.identity, state.probability, value) for state, value, _ in outcomes
    )
    scenario_assignments = tuple(
        (state.identity, state.probability, tuple(sorted(state.assignments)))
        for state in sorted(scenarios, key=lambda item: item.identity)
    )
    if refused:
        return {
            "status": "unavailable",
            "source": source,
            "window": window,
            "taxon_axis": taxon_axis,
            "scenario_assignments": scenario_assignments,
            "scenario_inputs": scenario_inputs,
            "scenario_outcomes": scenario_outcomes,
            "refused": refused,
            "refused_probability": refused_mass,
            "probability_policy": "no_conditional_renormalization",
        }
    output_width = len(outcomes[0][1])
    if any(len(value) != output_width for _, value, _ in outcomes):
        raise ValueError("inverse output dimensions differ across chronology states")
    average_input = tuple(
        sum(
            (state.probability * composition[i] for state, composition, _ in prepared),
            Fraction(),
        )
        for i in range(len(taxon_axis))
    )
    try:
        inverse_average = inverse(tuple(float(value) for value in average_input))
    except ValueError as error:
        return {
            "status": "unavailable",
            "source": source,
            "window": window,
            "taxon_axis": taxon_axis,
            "scenario_assignments": scenario_assignments,
            "scenario_inputs": scenario_inputs,
            "scenario_outcomes": scenario_outcomes,
            "refused": [],
            "refused_probability": Fraction(),
            "probability_policy": "no_conditional_renormalization",
            "reason": "average_input_refused",
            "detail": str(error),
        }
    if (
        not isinstance(inverse_average, tuple)
        or len(inverse_average) != output_width
        or any(
            type(value) is not float or not math.isfinite(value)
            for value in inverse_average
        )
    ):
        raise ValueError("inverse of the average has invalid dimensions or values")
    average_inverse = tuple(
        math.fsum(float(state.probability) * value[i] for state, value, _ in outcomes)
        for i in range(output_width)
    )
    return {
        "status": "computed",
        "source": source,
        "window": window,
        "taxon_axis": taxon_axis,
        "scenario_assignments": scenario_assignments,
        "state_denominators": tuple(
            (state.identity, total) for state, _, total in prepared
        ),
        "scenario_inputs": scenario_inputs,
        "scenario_outcomes": scenario_outcomes,
        "mean_input": average_input,
        "inverse_of_mean": inverse_average,
        "mean_of_inverses": average_inverse,
        "refused": [],
        "refused_probability": Fraction(),
        "probability_policy": "no_conditional_renormalization",
    }
