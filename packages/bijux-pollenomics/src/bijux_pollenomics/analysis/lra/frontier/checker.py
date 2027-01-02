"""Independent exhaustive checker for the finite frontier certificate.

The checker reconstructs the complete schedule universe and constraints from
raw problem fields.  It establishes only the specified finite model, not the
historical validity of its graph, priors, area or pollen detection lag.
"""

from __future__ import annotations

from itertools import product

from .model import Certificate, History, Problem, validate


def check(
    problem: Problem, certificate: Certificate, *, max_candidates: int = 1_000_000
) -> bool:
    """Reject invalid witnesses, incomplete enumeration or incorrect minima."""
    validate(problem)
    if (
        type(certificate) is not Certificate
        or type(max_candidates) is not int
        or max_candidates < 1
        or type(certificate.candidate_count) is not int
        or type(certificate.feasible_count) is not int
        or any(
            value is not None and type(value) is not int
            for value in (
                certificate.minimum_introductions,
                certificate.minimum_new_area,
            )
        )
    ):
        return False
    for witness in (certificate.introduction_witness, certificate.area_witness):
        if witness is None:
            continue
        if (
            type(witness) is not History
            or any(
                not isinstance(items, tuple)
                for items in (
                    witness.initial,
                    witness.starts,
                    witness.ends,
                    witness.introductions,
                )
            )
            or any(
                value is not None and type(value) is not int
                for value in witness.starts + witness.ends
            )
            or any(
                not isinstance(value, str)
                for value in witness.initial + witness.introductions
            )
            or len(set(witness.introductions)) != len(witness.introductions)
        ):
            return False

    def same_history(actual: History, proposed: History | None) -> bool:
        return (
            proposed is not None
            and actual.initial == proposed.initial
            and actual.starts == proposed.starts
            and actual.ends == proposed.ends
            and set(actual.introductions) == set(proposed.introductions)
        )

    records = {c.identity: c for c in problem.cells}
    event_map = {e.identity: e for e in problem.introductions}
    names = tuple(records)
    candidate_count = 0
    feasible_count = 0
    minimum_events: int | None = None
    minimum_area: int | None = None
    introduction_witness_found = False
    area_witness_found = False
    for initial in problem.possible_initial:
        options = []
        for name in names:
            starts = (0,) if name in initial else tuple(range(1, problem.last_tick + 1))
            choices: list[tuple[int | None, int | None]] = (
                [] if name in initial else [(None, None)]
            )
            for start in starts:
                last = problem.last_tick + 1
                ends = (
                    range(start + 1, last + 1) if problem.allow_abandonment else (last,)
                )
                choices.extend((start, end) for end in ends)
            options.append(tuple(choices))
        for row in product(*options):
            spans = dict(zip(names, row, strict=True))
            for mask in range(2 ** len(problem.introductions)):
                candidate_count += 1
                if candidate_count > max_candidates:
                    return False
                events = tuple(
                    e.identity
                    for i, e in enumerate(problem.introductions)
                    if mask & (1 << i)
                )
                covered: set[str] = set()
                valid = True
                for event_id in events:
                    event = event_map[event_id]
                    if covered.intersection(event.cells) or any(
                        spans[cell][0] != event.tick for cell in event.cells
                    ):
                        valid = False
                        break
                    covered.update(event.cells)
                if not valid:
                    continue
                for name, (adoption_start, _) in spans.items():
                    if adoption_start is None or adoption_start == 0 or name in covered:
                        continue
                    has_source = False
                    for edge in problem.edges:
                        if edge.target != name:
                            continue
                        lo, hi = spans[edge.source]
                        if lo is None or hi is None:
                            continue
                        for delay in range(1, problem.last_tick + 1):
                            if (
                                lo <= adoption_start - delay < hi
                                and edge.minimum_speed * delay <= edge.distance
                                and edge.distance <= edge.maximum_speed * delay
                            ):
                                has_source = True
                                break
                        if has_source:
                            break
                    if not has_source:
                        valid = False
                        break
                if not valid:
                    continue
                for obs in problem.detections:
                    detection_start, detection_end = spans[obs.cell]
                    if (
                        detection_start is None
                        or detection_end is None
                        or not any(
                            obs.first_tick <= detection_start + lag <= obs.last_tick
                            and detection_start + lag < detection_end
                            for lag in range(obs.minimum_lag, obs.maximum_lag + 1)
                        )
                    ):
                        valid = False
                        break
                if not valid:
                    continue
                event_count = len(events)
                area = sum(
                    records[name].area
                    for name, (start, _) in spans.items()
                    if start is not None and start > 0
                )
                if (
                    problem.maximum_introductions is not None
                    and event_count > problem.maximum_introductions
                ) or (
                    problem.maximum_new_area is not None
                    and area > problem.maximum_new_area
                ):
                    continue
                feasible_count += 1
                if minimum_events is None or event_count < minimum_events:
                    minimum_events = event_count
                if minimum_area is None or area < minimum_area:
                    minimum_area = area
                witness = History(
                    initial, tuple(x[0] for x in row), tuple(x[1] for x in row), events
                )
                if (
                    same_history(witness, certificate.introduction_witness)
                    and event_count == certificate.minimum_introductions
                ):
                    introduction_witness_found = True
                if (
                    same_history(witness, certificate.area_witness)
                    and area == certificate.minimum_new_area
                ):
                    area_witness_found = True
    if (
        candidate_count != certificate.candidate_count
        or feasible_count != certificate.feasible_count
    ):
        return False
    if (
        minimum_events != certificate.minimum_introductions
        or minimum_area != certificate.minimum_new_area
    ):
        return False
    if feasible_count == 0:
        return (
            certificate.introduction_witness is None
            and certificate.area_witness is None
        )
    return introduction_witness_found and area_witness_found
