"""Exact finite cultivation-front hypotheses over explicitly declared ticks.

This model is synthetic unless its graph, observations and delay limits have
separately qualified physical meaning.  A tick is an ordered time step; two
positive-delay steps may fall in the same coarser reporting period.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Cell:
    """An allowed source cell, with exact positive integer area units."""

    identity: str
    area: int
    x: int
    y: int


@dataclass(frozen=True)
class Edge:
    """Directed transport at a bounded mean speed, in distance units per tick."""

    source: str
    target: str
    distance: int
    minimum_speed: Fraction
    maximum_speed: Fraction


@dataclass(frozen=True)
class Introduction:
    """One event activating its declared nonempty group of cells at one tick."""

    identity: str
    tick: int
    cells: tuple[str, ...]


@dataclass(frozen=True)
class Detection:
    """A detection interval and a nonnegative lag from first adoption."""

    cell: str
    first_tick: int
    last_tick: int
    minimum_lag: int
    maximum_lag: int


@dataclass(frozen=True)
class Problem:
    """A complete finite hypothesis set; initial sets are alternatives, not data."""

    cells: tuple[Cell, ...]
    edges: tuple[Edge, ...]
    introductions: tuple[Introduction, ...]
    possible_initial: tuple[tuple[str, ...], ...]
    detections: tuple[Detection, ...]
    last_tick: int
    ticks_per_period: int
    allow_abandonment: bool
    maximum_introductions: int | None = None
    maximum_new_area: int | None = None


@dataclass(frozen=True)
class History:
    """A candidate schedule: absent cells use (None, None); end is exclusive."""

    initial: tuple[str, ...]
    starts: tuple[int | None, ...]
    ends: tuple[int | None, ...]
    introductions: tuple[str, ...]


@dataclass(frozen=True)
class Certificate:
    """Exact objective minima and witnesses over the declared finite universe."""

    candidate_count: int
    feasible_count: int
    minimum_introductions: int | None
    minimum_new_area: int | None
    introduction_witness: History | None
    area_witness: History | None


def validate(problem: Problem) -> None:
    """Reject malformed model assumptions without treating them as observations."""
    if (
        not isinstance(problem, Problem)
        or type(problem.last_tick) is not int
        or not 1 <= problem.last_tick <= 12
        or type(problem.ticks_per_period) is not int
        or problem.ticks_per_period < 1
        or type(problem.allow_abandonment) is not bool
        or any(
            not isinstance(items, tuple)
            for items in (
                problem.cells,
                problem.edges,
                problem.introductions,
                problem.possible_initial,
                problem.detections,
            )
        )
        or not problem.cells
        or len(problem.cells) > 8
        or len(problem.introductions) > 16
        or len(problem.possible_initial) > 256
        or any(
            bound is not None and (type(bound) is not int or bound < 0)
            for bound in (problem.maximum_introductions, problem.maximum_new_area)
        )
    ):
        raise ValueError("finite frontier horizon, period or cell domain differs")
    if (
        any(type(cell) is not Cell for cell in problem.cells)
        or any(type(edge) is not Edge for edge in problem.edges)
        or any(type(event) is not Introduction for event in problem.introductions)
        or any(type(obs) is not Detection for obs in problem.detections)
        or any(
            not isinstance(initial, tuple)
            or any(not isinstance(name, str) for name in initial)
            for initial in problem.possible_initial
        )
    ):
        raise ValueError("finite frontier input records differ")
    names = tuple(c.identity for c in problem.cells)
    if (
        any(not isinstance(n, str) or not n or n != n.strip() for n in names)
        or len(set(names)) != len(names)
        or any(
            type(c.area) is not int
            or c.area <= 0
            or type(c.x) is not int
            or type(c.y) is not int
            for c in problem.cells
        )
    ):
        raise ValueError("cells require distinct identities and positive exact areas")
    domain = set(names)
    if not problem.possible_initial or len(set(problem.possible_initial)) != len(
        problem.possible_initial
    ):
        raise ValueError("initial-state alternatives must be nonempty and distinct")
    if any(
        len(set(initial)) != len(initial)
        or tuple(sorted(initial)) != initial
        or not set(initial) <= domain
        for initial in problem.possible_initial
    ):
        raise ValueError("initial-state alternatives contain invalid cell identities")
    edges: set[tuple[str, str]] = set()
    for edge in problem.edges:
        pair = (edge.source, edge.target)
        if (
            not isinstance(edge.source, str)
            or not isinstance(edge.target, str)
            or edge.source not in domain
            or edge.target not in domain
            or edge.source == edge.target
            or pair in edges
            or type(edge.distance) is not int
            or edge.distance <= 0
            or type(edge.minimum_speed) is not Fraction
            or type(edge.maximum_speed) is not Fraction
            or not 0 < edge.minimum_speed <= edge.maximum_speed
        ):
            raise ValueError("directed edge or transport-time range differs")
        edges.add(pair)
    event_ids: set[str] = set()
    for event in problem.introductions:
        if (
            not isinstance(event.identity, str)
            or not event.identity
            or event.identity != event.identity.strip()
            or event.identity in event_ids
            or type(event.tick) is not int
            or not 1 <= event.tick <= problem.last_tick
            or not isinstance(event.cells, tuple)
            or not event.cells
            or any(not isinstance(cell, str) for cell in event.cells)
            or len(set(event.cells)) != len(event.cells)
            or tuple(sorted(event.cells)) != event.cells
            or not set(event.cells) <= domain
        ):
            raise ValueError("introduction event identity, tick or cells differ")
        event_ids.add(event.identity)
    detection_cells: set[str] = set()
    for obs in problem.detections:
        if (
            not isinstance(obs.cell, str)
            or obs.cell not in domain
            or obs.cell in detection_cells
            or any(
                type(value) is not int or value < 0
                for value in (
                    obs.first_tick,
                    obs.last_tick,
                    obs.minimum_lag,
                    obs.maximum_lag,
                )
            )
            or obs.minimum_lag > obs.maximum_lag
        ):
            raise ValueError("detection interval or lag domain differs")
        detection_cells.add(obs.cell)
        # first_tick > last_tick is a valid contradictory observation, not a model error.
