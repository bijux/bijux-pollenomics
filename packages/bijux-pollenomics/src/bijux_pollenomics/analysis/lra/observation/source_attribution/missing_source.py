"""Exact finite lower bounds on a conditional missing-source contribution."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


def _nonnegative(values: tuple[Fraction, ...]) -> bool:
    return all(isinstance(value, Fraction) and value >= 0 for value in values)


@dataclass(frozen=True)
class LinearExperiment:
    """Declared nonnegative response axes and an absolute observation-error box."""

    axes: tuple[str, ...]
    response: tuple[tuple[Fraction, ...], ...]
    omitted_response: tuple[Fraction, ...]
    observed: tuple[Fraction, ...]
    absolute_error: tuple[Fraction, ...]

    def __post_init__(self) -> None:
        rows = len(self.axes)
        if (
            rows == 0
            or any(not isinstance(axis, str) or not axis.strip() for axis in self.axes)
            or len(set(self.axes)) != rows
            or len(self.response) != rows
            or not self.response[0]
            or len(self.omitted_response) != rows
            or len(self.observed) != rows
            or len(self.absolute_error) != rows
            or any(
                len(row) != len(self.response[0]) or not _nonnegative(row)
                for row in self.response
            )
            or not _nonnegative(self.omitted_response)
            or not _nonnegative(self.observed)
            or not _nonnegative(self.absolute_error)
        ):
            raise ValueError("invalid axes, responses, observations or error budget")


@dataclass(frozen=True)
class Candidate:
    """A represented simplex state and nonnegative omitted-source amplitude."""

    vegetation: tuple[Fraction, ...]
    amplitude: Fraction

    def __post_init__(self) -> None:
        if (
            not self.vegetation
            or not _nonnegative(self.vegetation)
            or sum(self.vegetation, Fraction(0)) != 1
            or not isinstance(self.amplitude, Fraction)
            or self.amplitude < 0
        ):
            raise ValueError(
                "candidate must have a simplex state and nonnegative amplitude"
            )


@dataclass(frozen=True)
class Minimum:
    """Global finite-family minimum with an attaining witness and all feasible states."""

    amplitude: Fraction
    witness: Candidate
    feasible: tuple[Candidate, ...]


def minimum_missing_source(
    experiment: LinearExperiment, candidates: tuple[Candidate, ...]
) -> Minimum | None:
    """Exhaustively solve the supplied nonempty finite model family.

    The minimum and infeasibility conclusion apply only to the represented
    candidates and box. They cannot establish a cause or an unenumerated model.
    """
    if not isinstance(experiment, LinearExperiment) or not candidates:
        raise ValueError(
            "an experiment and nonempty finite candidate family are required"
        )
    if any(
        not isinstance(c, Candidate) or len(c.vegetation) != len(experiment.response[0])
        for c in candidates
    ):
        raise ValueError("candidate vegetation axes must match the response")
    feasible = []
    for candidate in candidates:
        prediction = tuple(
            sum(
                (a * v for a, v in zip(row, candidate.vegetation, strict=True)),
                Fraction(0),
            )
            + b * candidate.amplitude
            for row, b in zip(
                experiment.response, experiment.omitted_response, strict=True
            )
        )
        if all(
            abs(observed - predicted) <= error
            for observed, predicted, error in zip(
                experiment.observed, prediction, experiment.absolute_error, strict=True
            )
        ):
            feasible.append(candidate)
    if not feasible:
        return None
    witness = min(feasible, key=lambda candidate: candidate.amplitude)
    return Minimum(witness.amplitude, witness, tuple(feasible))
