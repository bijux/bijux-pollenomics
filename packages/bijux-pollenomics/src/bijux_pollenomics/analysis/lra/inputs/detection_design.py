"""Finite synthetic counting designs under an explicit binary observation model."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Literal

from .stopped_counts import stopped_count_probability


def _probability(value: Fraction | None, label: str) -> Fraction:
    if type(value) is not Fraction or not 0 <= value <= 1:
        raise ValueError(f"{label} must be a calibrated exact probability")
    return value


@dataclass(frozen=True)
class DetectionModel:
    """Two fixed prevalence hypotheses, prior, and decision losses."""

    absent_prevalence: Fraction
    present_prevalence: Fraction
    prior_present: Fraction
    false_positive_loss: Fraction
    false_negative_loss: Fraction

    def __post_init__(self) -> None:
        _probability(self.absent_prevalence, "first prevalence")
        _probability(self.present_prevalence, "second prevalence")
        _probability(self.prior_present, "prior")
        if self.absent_prevalence == self.present_prevalence:
            raise ValueError("prevalence hypotheses must be distinct")
        if any(
            type(loss) is not Fraction or loss <= 0
            for loss in (self.false_positive_loss, self.false_negative_loss)
        ):
            raise ValueError("decision losses must be positive exact fractions")


@dataclass(frozen=True)
class CountingDesign:
    """Calibrated binary channel and fixed or target-or-cap stopping rule."""

    source_id: str
    sensitivity: Fraction | None
    specificity: Fraction | None
    cost_per_count: Fraction
    cap: int
    target: int | None = None

    def __post_init__(self) -> None:
        if not self.source_id.strip():
            raise ValueError("design identity must be nonempty")
        _probability(self.sensitivity, "sensitivity")
        _probability(self.specificity, "specificity")
        if type(self.cost_per_count) is not Fraction or self.cost_per_count <= 0:
            raise ValueError("count cost must be a positive exact fraction")
        if type(self.cap) is not int or not 0 <= self.cap <= 100:
            raise ValueError("count cap must be an integer between 0 and 100")
        if self.target is not None and (
            type(self.target) is not int or self.target < 1 or self.cap == 0
        ):
            raise ValueError("a sequential target requires a positive cap and target")


@dataclass(frozen=True)
class DetectionWitness:
    """A design's worst-case expenditure and exact optimal terminal risk."""

    source_id: str
    maximum_cost: Fraction
    expected_loss: Fraction


def _observed_probability(
    prevalence: Fraction, sensitivity: Fraction, specificity: Fraction
) -> Fraction:
    return prevalence * sensitivity + (1 - prevalence) * (1 - specificity)


def _outcomes(
    design: CountingDesign, probability: Fraction
) -> dict[tuple[int, int], Fraction]:
    if design.cap == 0:
        return {(0, 0): Fraction(1)}
    if design.target is None:
        return {
            (count, design.cap - count): math.comb(design.cap, count)
            * probability**count
            * (1 - probability) ** (design.cap - count)
            for count in range(design.cap + 1)
        }
    outcomes = {}
    for n in range(design.target, design.cap + 1):
        row = stopped_count_probability(
            probability=probability,
            target=design.target,
            cap=design.cap,
            target_count=design.target,
            other_count=n - design.target,
        )
        outcomes[(row.target_count, row.other_count)] = row.probability
    for count in range(min(design.target, design.cap + 1)):
        row = stopped_count_probability(
            probability=probability,
            target=design.target,
            cap=design.cap,
            target_count=count,
            other_count=design.cap - count,
        )
        outcomes[(row.target_count, row.other_count)] = row.probability
    return outcomes


@dataclass(frozen=True)
class DetectionOutcome:
    """One terminal statistic with conditional probabilities and Bayes actions."""

    target_count: int
    other_count: int
    first_probability: Fraction
    second_probability: Fraction
    actions: tuple[Literal["first", "second"], ...]
    weighted_loss: Fraction


def detection_outcomes(
    model: DetectionModel, design: CountingDesign
) -> tuple[DetectionOutcome, ...]:
    """Retain all terminal statistics, including zero target observations."""
    sensitivity = _probability(design.sensitivity, "sensitivity")
    specificity = _probability(design.specificity, "specificity")
    first = _outcomes(
        design, _observed_probability(model.absent_prevalence, sensitivity, specificity)
    )
    second = _outcomes(
        design,
        _observed_probability(model.present_prevalence, sensitivity, specificity),
    )
    if (
        first.keys() != second.keys()
        or sum(first.values(), Fraction(0)) != 1
        or sum(second.values(), Fraction(0)) != 1
    ):
        raise ValueError("stopping outcome population is incomplete")
    rows = []
    for key in first:
        second_action_loss = (
            (1 - model.prior_present) * first[key] * model.false_positive_loss
        )
        first_action_loss = (
            model.prior_present * second[key] * model.false_negative_loss
        )
        actions: tuple[Literal["first", "second"], ...]
        if (1 - model.prior_present) * first[key] + model.prior_present * second[
            key
        ] == 0:
            actions = ()
        elif first_action_loss < second_action_loss:
            actions = ("first",)
        elif second_action_loss < first_action_loss:
            actions = ("second",)
        else:
            actions = ("first", "second")
        rows.append(
            DetectionOutcome(
                key[0],
                key[1],
                first[key],
                second[key],
                actions,
                min(first_action_loss, second_action_loss),
            )
        )
    return tuple(rows)


def evaluate_detection_design(
    model: DetectionModel, design: CountingDesign
) -> DetectionWitness:
    """Minimize prior expected loss at each complete stopped statistic.

    The cap times per-count cost is a conservative maximum expenditure. Channel
    calibration, IID observations and the prior are declared assumptions.
    """
    rows = detection_outcomes(model, design)
    return DetectionWitness(
        design.source_id,
        design.cap * design.cost_per_count,
        sum((row.weighted_loss for row in rows), Fraction(0)),
    )


def optimal_detection_designs(
    model: DetectionModel, designs: tuple[CountingDesign, ...], *, budget: Fraction
) -> tuple[DetectionWitness, ...]:
    """Enumerate all least-risk designs whose worst-case cost fits the budget."""
    if type(budget) is not Fraction or budget < 0:
        raise ValueError("budget must be a nonnegative exact fraction")
    if not designs or len({design.source_id for design in designs}) != len(designs):
        raise ValueError("design identities must be nonempty and unique")
    feasible = tuple(
        witness
        for design in designs
        if (witness := evaluate_detection_design(model, design)).maximum_cost <= budget
    )
    if not feasible:
        return ()
    optimum = min(witness.expected_loss for witness in feasible)
    return tuple(witness for witness in feasible if witness.expected_loss == optimum)


@dataclass(frozen=True)
class MinimaxPolicy:
    """One common terminal policy and its exact worst-case finite-family risk."""

    outcomes: tuple[tuple[int, int], ...]
    actions: tuple[Literal["first", "second"], ...]
    worst_loss: Fraction
    worst_states: tuple[str, ...]


def minimax_calibration_policy(
    model: DetectionModel, family: tuple[CountingDesign, ...]
) -> tuple[MinimaxPolicy, ...]:
    """Enumerate common decisions over a declared finite calibration family.

    One policy is used for every state: it cannot adapt to the unknown channel.
    This is a minimax result only for the explicitly listed alternatives, not
    for every possible sensitivity and specificity.
    """
    from itertools import product

    if not family or len({design.source_id for design in family}) != len(family):
        raise ValueError("calibration states must be nonempty and uniquely named")
    reference = family[0]
    if any(
        (design.cap, design.target, design.cost_per_count)
        != (reference.cap, reference.target, reference.cost_per_count)
        for design in family
    ):
        raise ValueError("calibration states must share one stopping and cost contract")
    rows_by_state = tuple(detection_outcomes(model, design) for design in family)
    outcome_keys = tuple(
        (row.target_count, row.other_count) for row in rows_by_state[0]
    )
    if len(outcome_keys) > 12:
        raise ValueError("terminal policy space exceeds the enumeration limit")
    if any(
        tuple((row.target_count, row.other_count) for row in rows) != outcome_keys
        for rows in rows_by_state
    ):
        raise ValueError("calibration states must share the same terminal outcomes")
    policies = []
    action_values: tuple[Literal["first", "second"], ...] = ("first", "second")
    for actions in product(action_values, repeat=len(outcome_keys)):
        losses = []
        for rows in rows_by_state:
            loss = sum(
                (
                    model.prior_present
                    * row.second_probability
                    * model.false_negative_loss
                    if action == "first"
                    else (1 - model.prior_present)
                    * row.first_probability
                    * model.false_positive_loss
                    for action, row in zip(actions, rows, strict=True)
                ),
                Fraction(0),
            )
            losses.append(loss)
        worst = max(losses)
        policies.append(
            MinimaxPolicy(
                outcome_keys,
                actions,
                worst,
                tuple(
                    design.source_id
                    for design, loss in zip(family, losses, strict=True)
                    if loss == worst
                ),
            )
        )
    minimum = min(policy.worst_loss for policy in policies)
    return tuple(policy for policy in policies if policy.worst_loss == minimum)
