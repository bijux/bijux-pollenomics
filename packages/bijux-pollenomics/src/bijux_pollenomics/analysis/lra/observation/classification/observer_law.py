"""Exact finite observer laws and joint cereal-contrast support."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import comb
from typing import Literal


@dataclass(frozen=True, slots=True)
class ObserverScenario:
    """Joint period prevalences and a shared classification protocol."""

    identity: str
    old: Fraction
    new: Fraction
    # Each pair gives P(record cereal | noncereal), P(record cereal | cereal).
    observers: tuple[tuple[Fraction, Fraction], ...]
    dependence: Literal["independent", "shared"]


def _fraction(value: object) -> bool:
    return type(value) is Fraction and 0 <= value <= 1


def joint_law(
    prevalence: Fraction,
    observers: tuple[tuple[Fraction, Fraction], ...],
    dependence: Literal["independent", "shared"],
) -> tuple[tuple[tuple[int, ...], Fraction], ...]:
    """Return the full same-specimen binary-label law, including zero cells."""
    if (
        not _fraction(prevalence)
        or not isinstance(observers, tuple)
        or not 1 <= len(observers) <= 8
        or any(
            not isinstance(row, tuple)
            or len(row) != 2
            or any(not _fraction(value) for value in row)
            for row in observers
        )
        or dependence not in ("independent", "shared")
    ):
        raise ValueError("exact probabilities and a finite observer roster required")
    if dependence == "shared" and len(set(observers)) != 1:
        raise ValueError("the shared-label model requires identical observer laws")
    outcomes = []
    for labels in product((0, 1), repeat=len(observers)):
        probability = Fraction()
        for latent, weight in ((0, 1 - prevalence), (1, prevalence)):
            if dependence == "shared":
                q = observers[0][latent]
                conditional = (
                    (q if labels[0] else 1 - q) if len(set(labels)) == 1 else Fraction()
                )
            else:
                conditional = Fraction(1)
                for label, matrix in zip(labels, observers, strict=True):
                    q = matrix[latent]
                    conditional *= q if label else 1 - q
            probability += weight * conditional
        outcomes.append((labels, probability))
    return tuple(outcomes)


def identify_reference(
    truth_and_labels: tuple[tuple[int, tuple[int, ...], Fraction], ...],
) -> tuple[Fraction, tuple[tuple[Fraction, Fraction], ...]]:
    """Recover prevalence and observer marginals from an exact anchored joint law."""
    if not isinstance(truth_and_labels, tuple) or not truth_and_labels:
        raise ValueError("a nonempty exact reference law is required")
    counts: dict[tuple[int, tuple[int, ...]], Fraction] = {}
    n_observers: int | None = None
    for row in truth_and_labels:
        if (
            not isinstance(row, tuple)
            or len(row) != 3
            or type(row[0]) is not int
            or row[0] not in (0, 1)
            or not isinstance(row[1], tuple)
            or not 1 <= len(row[1]) <= 8
            or any(type(label) is not int or label not in (0, 1) for label in row[1])
            or not _fraction(row[2])
        ):
            raise ValueError("invalid reference law cell")
        truth, labels, probability = row
        if n_observers is None:
            n_observers = len(labels)
        if len(labels) != n_observers or (truth, labels) in counts:
            raise ValueError("reference cells require unique matching axes")
        counts[truth, labels] = probability
    if n_observers is None or set(counts) != {
        (truth, labels)
        for truth in (0, 1)
        for labels in product((0, 1), repeat=n_observers)
    }:
        raise ValueError("reference law must contain every truth and label cell")
    if sum(counts.values(), Fraction()) != 1:
        raise ValueError("reference law must be normalized")
    mass = tuple(
        sum((p for (z, _), p in counts.items() if z == t), Fraction()) for t in (0, 1)
    )
    if 0 in mass:
        raise ValueError("both latent categories require positive reference support")

    def rate(observer: int, truth: int) -> Fraction:
        return (
            sum(
                (
                    p
                    for (z, labels), p in counts.items()
                    if z == truth and labels[observer] == 1
                ),
                Fraction(),
            )
            / mass[truth]
        )

    rates = tuple((rate(j, 0), rate(j, 1)) for j in range(n_observers))
    return mass[1], rates


def contrast_bounds(
    scenarios: tuple[ObserverScenario, ...],
    old_law: tuple[tuple[tuple[int, ...], Fraction], ...],
    new_law: tuple[tuple[tuple[int, ...], Fraction], ...],
    anchored_old: Fraction | None = None,
) -> tuple[Fraction, Fraction, tuple[str, ...], tuple[str, ...]] | None:
    """Exhaust the same complete protocol scenarios at both periods."""
    if not isinstance(scenarios, tuple) or not scenarios:
        raise ValueError("a nonempty finite scenario tuple is required")

    def validated_law(
        law: tuple[tuple[tuple[int, ...], Fraction], ...],
    ) -> dict[tuple[int, ...], Fraction]:
        if not isinstance(law, tuple) or not law:
            raise ValueError("a complete joint law must be a nonempty tuple")
        cells: dict[tuple[int, ...], Fraction] = {}
        width: int | None = None
        for row in law:
            if (
                not isinstance(row, tuple)
                or len(row) != 2
                or not isinstance(row[0], tuple)
                or not 1 <= len(row[0]) <= 8
                or any(
                    type(label) is not int or label not in (0, 1) for label in row[0]
                )
                or not _fraction(row[1])
            ):
                raise ValueError("invalid joint label-law cell")
            labels, probability = row
            if width is None:
                width = len(labels)
            if len(labels) != width or labels in cells:
                raise ValueError("joint label cells must have unique matching axes")
            cells[labels] = probability
        if width is None or set(cells) != set(product((0, 1), repeat=width)):
            raise ValueError("joint label law must include every outcome")
        if sum(cells.values(), Fraction()) != 1:
            raise ValueError("joint label law must be normalized")
        return cells

    old_cells, new_cells = validated_law(old_law), validated_law(new_law)
    if set(old_cells) != set(new_cells):
        raise ValueError("period laws require the same observer axes")
    if anchored_old is not None and not _fraction(anchored_old):
        raise ValueError("an exact unit-interval anchor is required")
    names: set[str] = set()
    feasible: list[tuple[str, Fraction]] = []
    for scenario in scenarios:
        if (
            not isinstance(scenario, ObserverScenario)
            or type(scenario.identity) is not str
            or not scenario.identity
            or scenario.identity != scenario.identity.strip()
            or scenario.identity in names
        ):
            raise ValueError("unique canonical scenario identities required")
        names.add(scenario.identity)
        old = joint_law(scenario.old, scenario.observers, scenario.dependence)
        new = joint_law(scenario.new, scenario.observers, scenario.dependence)
        if (
            dict(old) == old_cells
            and dict(new) == new_cells
            and (anchored_old is None or scenario.old == anchored_old)
        ):
            feasible.append((scenario.identity, scenario.new - scenario.old))
    if not feasible:
        return None
    lo, hi = min(v for _, v in feasible), max(v for _, v in feasible)
    return (
        lo,
        hi,
        tuple(k for k, v in feasible if v == lo),
        tuple(k for k, v in feasible if v == hi),
    )


def all_positive_size(n: int, false_positive: Fraction) -> Fraction:
    """Exact null size for independent specimens under one fixed null law."""
    if type(n) is not int or not 1 <= n <= 10000 or not _fraction(false_positive):
        raise ValueError(
            "positive specimen count and exact false-positive rate required"
        )
    return false_positive**n


def count_probability(n: int, k: int, probability: Fraction) -> Fraction:
    """Exact binomial count probability for independent specimens."""
    if (
        type(n) is not int
        or not 0 <= n <= 10000
        or type(k) is not int
        or not 0 <= k <= n
        or not _fraction(probability)
    ):
        raise ValueError("valid count and exact success probability required")
    return comb(n, k) * probability**k * (1 - probability) ** (n - k)
