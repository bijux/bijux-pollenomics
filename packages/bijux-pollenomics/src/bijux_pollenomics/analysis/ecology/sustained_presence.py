"""Exact finite-history sensitivity for sustained cover on a common time axis."""

from dataclasses import dataclass
from fractions import Fraction

Q = Fraction
Knot = tuple[Q, Q]


@dataclass(frozen=True)
class PresenceResult:
    """Exact candidate starts; a missing interval means no sustained event."""

    feasible: tuple[int, ...]
    starts: tuple[tuple[int, tuple[tuple[Q, Q], ...]], ...]
    forced: bool | None


def _validate(knots: tuple[Knot, ...]) -> None:
    if (
        not isinstance(knots, tuple)
        or len(knots) < 2
        or any(
            not isinstance(k, tuple)
            or len(k) != 2
            or any(type(x) is not Q for x in k)
            or not 0 <= k[1] <= 1
            for k in knots
        )
        or any(a[0] >= b[0] for a, b in zip(knots, knots[1:], strict=False))
    ):
        raise ValueError("a continuous piecewise-linear cover history is required")


def _value(knots: tuple[Knot, ...], t: Q) -> Q | None:
    for (a, x), (b, y) in zip(knots, knots[1:], strict=False):
        if a <= t <= b:
            return x + (y - x) * (t - a) / (b - a)
    return None


def _starts(
    knots: tuple[Knot, ...], threshold: Q, duration: Q
) -> tuple[tuple[Q, Q], ...]:
    episodes: list[tuple[Q, Q]] = []
    for (a, x), (b, y) in zip(knots, knots[1:], strict=False):
        if x < threshold and y < threshold:
            continue
        if x >= threshold and y >= threshold:
            start, end = a, b
        else:
            crossing = a + (threshold - x) * (b - a) / (y - x)
            start, end = (a, crossing) if x >= threshold else (crossing, b)
        if episodes and episodes[-1][1] == start:
            episodes[-1] = (episodes[-1][0], end)
        else:
            episodes.append((start, end))
    return tuple((a, b - duration) for a, b in episodes if b - a >= duration)


def sustained_presence(
    histories: tuple[tuple[Knot, ...], ...],
    observations: tuple[Knot, ...],
    *,
    threshold: Q,
    duration: Q,
    detections: tuple[tuple[Q, bool], ...] = (),
    detection_threshold: Q | None = None,
) -> PresenceResult:
    """Enumerate finite histories under exact cover and deterministic detection."""
    if (
        not isinstance(histories, tuple)
        or not histories
        or not isinstance(observations, tuple)
        or type(threshold) is not Q
        or not 0 < threshold <= 1
        or type(duration) is not Q
        or duration <= 0
    ):
        raise ValueError("nonempty histories, positive threshold and duration required")
    for history in histories:
        _validate(history)
    if any(
        not isinstance(o, tuple)
        or len(o) != 2
        or any(type(x) is not Q for x in o)
        or not 0 <= o[1] <= 1
        for o in observations
    ):
        raise ValueError("observations require exact time and cover")
    if not isinstance(detections, tuple) or any(
        not isinstance(o, tuple)
        or len(o) != 2
        or type(o[0]) is not Q
        or type(o[1]) is not bool
        for o in detections
    ):
        raise ValueError("detections require exact times and boolean outcomes")
    if detections and (
        type(detection_threshold) is not Q or not 0 < detection_threshold <= 1
    ):
        raise ValueError("detections require a positive exact threshold")
    if any(
        _value(history, t) is None for history in histories for t, _ in observations
    ):
        raise ValueError("observation time is outside a history's support")
    if any(_value(history, t) is None for history in histories for t, _ in detections):
        raise ValueError("detection time is outside a history's support")

    def agrees(history: tuple[Knot, ...], t: Q, observed: bool) -> bool:
        value = _value(history, t)
        if value is None or detection_threshold is None:
            raise ValueError("detection support is unavailable")
        return (value >= detection_threshold) == observed

    feasible = tuple(
        i
        for i, history in enumerate(histories)
        if all(_value(history, t) == observed for t, observed in observations)
        and all(agrees(history, t, observed) for t, observed in detections)
    )
    starts = tuple((i, _starts(histories[i], threshold, duration)) for i in feasible)
    return PresenceResult(
        feasible,
        starts,
        all(bool(windows) for _, windows in starts) if starts else None,
    )
