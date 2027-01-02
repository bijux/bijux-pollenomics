"""Exact enumeration of a declared finite frontier model."""

from __future__ import annotations

from collections.abc import Iterator
from itertools import product
from math import prod

from .contracts import (
    Cell,
    Certificate,
    Detection,
    Edge,
    History,
    Introduction,
    Problem,
    validate,
)

__all__ = [
    "Cell",
    "Certificate",
    "Detection",
    "Edge",
    "History",
    "Introduction",
    "Problem",
    "detection_witness",
    "feasible",
    "optimize",
    "schedules",
    "universe_size",
    "validate",
]


def _cell_options(
    problem: Problem, initial: tuple[str, ...], name: str
) -> tuple[tuple[int | None, int | None], ...]:
    starts: tuple[int, ...]
    if name in initial:
        starts = (0,)
        absent: tuple[tuple[int | None, int | None], ...] = ()
    else:
        starts = tuple(range(1, problem.last_tick + 1))
        absent = ((None, None),)
    return absent + tuple(
        (start, end)
        for start in starts
        for end in (
            range(start + 1, problem.last_tick + 2)
            if problem.allow_abandonment
            else (problem.last_tick + 1,)
        )
    )


def universe_size(problem: Problem) -> int:
    """Count every schedule and every event subset, including infeasible ones."""
    validate(problem)
    return sum(
        prod(
            len(_cell_options(problem, initial, cell.identity))
            for cell in problem.cells
        )
        * 2 ** len(problem.introductions)
        for initial in problem.possible_initial
    )


def schedules(
    problem: Problem, *, max_candidates: int = 1_000_000
) -> Iterator[History]:
    """Exhaustively enumerate the complete finite domain or refuse its size."""
    size = universe_size(problem)
    if type(max_candidates) is not int or max_candidates < 1 or size > max_candidates:
        raise ValueError("frontier universe exceeds the exact enumeration limit")
    for initial in problem.possible_initial:
        domains = tuple(
            _cell_options(problem, initial, cell.identity) for cell in problem.cells
        )
        for times in product(*domains):
            for chosen in product((False, True), repeat=len(problem.introductions)):
                yield History(
                    initial,
                    tuple(t[0] for t in times),
                    tuple(t[1] for t in times),
                    tuple(
                        e.identity
                        for e, selected in zip(
                            problem.introductions, chosen, strict=True
                        )
                        if selected
                    ),
                )


def _feasible_validated(problem: Problem, history: History) -> bool:
    if (
        not isinstance(history, History)
        or not isinstance(history.initial, tuple)
        or not isinstance(history.starts, tuple)
        or not isinstance(history.ends, tuple)
        or not isinstance(history.introductions, tuple)
        or any(
            value is not None and type(value) is not int
            for value in history.starts + history.ends
        )
        or any(
            not isinstance(value, str)
            for value in history.initial + history.introductions
        )
        or history.initial not in problem.possible_initial
        or len(history.starts) != len(problem.cells)
        or len(history.ends) != len(problem.cells)
    ):
        return False
    active: dict[str, tuple[int, int]] = {}
    for cell, start, end in zip(
        problem.cells, history.starts, history.ends, strict=True
    ):
        if (start, end) not in _cell_options(problem, history.initial, cell.identity):
            return False
        if start is not None and end is not None:
            active[cell.identity] = (start, end)
    events = {e.identity: e for e in problem.introductions}
    if len(set(history.introductions)) != len(history.introductions) or not set(
        history.introductions
    ) <= set(events):
        return False
    introduced: set[str] = set()
    for identity in history.introductions:
        event = events[identity]
        if any(
            cell in introduced or cell not in active or active[cell][0] != event.tick
            for cell in event.cells
        ):
            return False
        introduced.update(event.cells)
    for name, (start, _) in active.items():
        if start == 0 or name in introduced:
            continue
        if not any(
            edge.target == name
            and edge.source in active
            and any(
                active[edge.source][0] <= start - delay < active[edge.source][1]
                and edge.minimum_speed * delay
                <= edge.distance
                <= edge.maximum_speed * delay
                for delay in range(1, problem.last_tick + 1)
            )
            for edge in problem.edges
        ):
            return False
    for obs in problem.detections:
        if obs.cell not in active:
            return False
        start, end = active[obs.cell]
        if not any(
            obs.first_tick <= detection <= obs.last_tick and start <= detection < end
            for detection in range(start + obs.minimum_lag, start + obs.maximum_lag + 1)
        ):
            return False
    if (
        problem.maximum_introductions is not None
        and len(history.introductions) > problem.maximum_introductions
    ):
        return False
    area = sum(
        cell.area
        for cell in problem.cells
        if cell.identity in active and active[cell.identity][0] > 0
    )
    if problem.maximum_new_area is not None and area > problem.maximum_new_area:
        return False
    return True


def feasible(problem: Problem, history: History) -> bool:
    """Check an exact history after validating the declared model."""
    validate(problem)
    return _feasible_validated(problem, history)


def optimize(problem: Problem, *, max_candidates: int = 1_000_000) -> Certificate:
    """Enumerate feasible histories and minimize each declared objective separately."""
    count = universe_size(problem)
    feasible_count = 0
    minimum_events: int | None = None
    minimum_area: int | None = None
    intro: History | None = None
    area_witness: History | None = None
    for item in schedules(problem, max_candidates=max_candidates):
        if not _feasible_validated(problem, item):
            continue
        feasible_count += 1
        event_count = len(item.introductions)
        area = sum(
            cell.area
            for cell, start in zip(problem.cells, item.starts, strict=True)
            if start is not None and start != 0
        )
        if minimum_events is None or event_count < minimum_events:
            minimum_events, intro = event_count, item
        if minimum_area is None or area < minimum_area:
            minimum_area, area_witness = area, item
    return Certificate(
        count, feasible_count, minimum_events, minimum_area, intro, area_witness
    )


def detection_witness(
    problem: Problem, history: History
) -> tuple[tuple[str, int, int], ...]:
    """Return one exact detection tick and lag for each declared observation."""
    validate(problem)
    if not _feasible_validated(problem, history):
        raise ValueError("detection witness requires a feasible history")
    starts = {
        c.identity: start
        for c, start in zip(problem.cells, history.starts, strict=True)
    }
    results = []
    for obs in problem.detections:
        start = starts[obs.cell]
        assert start is not None
        for lag in range(obs.minimum_lag, obs.maximum_lag + 1):
            tick = start + lag
            end = history.ends[
                next(i for i, c in enumerate(problem.cells) if c.identity == obs.cell)
            ]
            assert end is not None
            if obs.first_tick <= tick <= obs.last_tick and tick < end:
                results.append((obs.cell, tick, lag))
                break
    return tuple(results)
