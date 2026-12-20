"""Decide a common two-category channel with exact separating witnesses."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Margin:
    """One identified cell's first-category fraction before and after."""

    identity: str
    before: Fraction
    after: Fraction


@dataclass(frozen=True)
class Channel:
    """First-output probabilities conditional on first and second input."""

    first: Fraction
    second: Fraction


@dataclass(frozen=True)
class Separator:
    """A source-keyed linear functional outside a necessary target interval."""

    coefficients: tuple[tuple[str, Fraction], ...]
    input_target: Fraction | None
    value: Fraction
    lower: Fraction
    upper: Fraction


@dataclass(frozen=True)
class ChannelResult:
    """Exact rank, feasibility and witnesses for a complete named panel."""

    axes: tuple[str, str]
    rows: tuple[Margin, ...]
    rank: int
    status: str
    channels: tuple[Channel, ...]
    unique: bool
    separator: Separator | None


def _validate(axes: tuple[str, str], rows: tuple[Margin, ...]) -> None:
    if (
        type(axes) is not tuple
        or len(axes) != 2
        or any(type(x) is not str or not x or x != x.strip() for x in axes)
        or axes[0] == axes[1]
    ):
        raise ValueError("Two distinct named categories are required")
    if (
        type(rows) is not tuple
        or not 1 <= len(rows) <= 64
        or any(type(row) is not Margin for row in rows)
    ):
        raise ValueError("A nonempty bounded panel of typed margins is required")
    if any(
        type(row.identity) is not str
        or not row.identity
        or row.identity != row.identity.strip()
        or type(row.before) is not Fraction
        or type(row.after) is not Fraction
        or not 0 <= row.before <= 1
        or not 0 <= row.after <= 1
        for row in rows
    ):
        raise ValueError("Every source identity and exact binary margin is required")
    if len({row.identity for row in rows}) != len(rows):
        raise ValueError("Duplicate cell identity")


def _output(channel: Channel, x: Fraction) -> Fraction:
    return channel.first * x + channel.second * (1 - x)


def _separator(
    rows: tuple[Margin, ...],
    coefficients: tuple[tuple[str, Fraction], ...],
    target: Fraction | None,
) -> Separator:
    lookup = {row.identity: row for row in rows}
    if len({key for key, _ in coefficients}) != len(coefficients) or any(
        key not in lookup or type(coef) is not Fraction for key, coef in coefficients
    ):
        raise ValueError("Separator identity differs from the panel")
    coefficient_sum = sum((coef for _, coef in coefficients), Fraction())
    input_sum = sum(
        (coef * lookup[key].before for key, coef in coefficients), Fraction()
    )
    value = sum((coef * lookup[key].after for key, coef in coefficients), Fraction())
    if target is None:
        if coefficient_sum != 0 or input_sum != 0:
            raise ValueError("Separator does not annihilate the input design")
        lo = hi = Fraction()
    else:
        if (
            type(target) is not Fraction
            or target not in (0, 1)
            or coefficient_sum != 1
            or input_sum != target
        ):
            raise ValueError("Separator does not select a channel endpoint")
        lo, hi = Fraction(), Fraction(1)
    if lo <= value <= hi:
        raise ValueError("Separator does not exclude a stochastic channel")
    return Separator(coefficients, target, value, lo, hi)


def analyze(axes: tuple[str, str], rows: tuple[Margin, ...]) -> ChannelResult:
    """Decide the exact shared channel and retain source-indexed witnesses."""
    _validate(axes, rows)
    first = rows[0]
    second = next((row for row in rows if row.before != first.before), None)
    if second is None:
        changed = next((row for row in rows if row.after != first.after), None)
        if changed is not None:
            sep = _separator(
                rows,
                ((first.identity, Fraction(1)), (changed.identity, Fraction(-1))),
                None,
            )
            return ChannelResult(axes, rows, 1, "infeasible", (), False, sep)
        p, q = first.before, first.after
        channels: tuple[Channel, ...]
        if p == 0:
            channels = (Channel(Fraction(), q), Channel(Fraction(1), q))
        elif p == 1:
            channels = (Channel(q, Fraction()), Channel(q, Fraction(1)))
        else:
            lo = max(Fraction(), (q - p) / (1 - p))
            hi = min(Fraction(1), q / (1 - p))
            channels = tuple(
                Channel((q - (1 - p) * v) / p, v) for v in dict.fromkeys((lo, hi))
            )
        if any(
            not 0 <= channel.first <= 1
            or not 0 <= channel.second <= 1
            or any(_output(channel, row.before) != row.after for row in rows)
            for channel in channels
        ):
            raise ValueError("Internal rank-one channel witness differs")
        return ChannelResult(
            axes, rows, 1, "feasible", channels, len(channels) == 1, None
        )
    delta = second.before - first.before
    for third in rows:
        c = (
            (first.identity, second.before - third.before),
            (second.identity, third.before - first.before),
            (third.identity, first.before - second.before),
        )
        if third.identity in (first.identity, second.identity):
            continue
        value = sum(
            (
                coef * row.after
                for (_, coef), row in zip(c, (first, second, third), strict=True)
            ),
            Fraction(),
        )
        if value:
            return ChannelResult(
                axes, rows, 2, "infeasible", (), False, _separator(rows, c, None)
            )
    beta = (second.before * first.after - first.before * second.after) / delta
    alpha = (
        (second.before - 1) * first.after + (1 - first.before) * second.after
    ) / delta
    endpoints = (
        (
            Fraction(),
            beta,
            (
                (first.identity, second.before / delta),
                (second.identity, -first.before / delta),
            ),
        ),
        (
            Fraction(1),
            alpha,
            (
                (first.identity, (second.before - 1) / delta),
                (second.identity, (1 - first.before) / delta),
            ),
        ),
    )
    for endpoint, value, endpoint_coefficients in endpoints:
        if not 0 <= value <= 1:
            return ChannelResult(
                axes,
                rows,
                2,
                "infeasible",
                (),
                False,
                _separator(rows, endpoint_coefficients, endpoint),
            )
    channel = Channel(alpha, beta)
    if any(_output(channel, row.before) != row.after for row in rows):
        raise ValueError("Internal full-panel channel witness differs")
    return ChannelResult(axes, rows, 2, "feasible", (channel,), True, None)


@dataclass(frozen=True)
class MarginError:
    """Caller-declared total-variation bounds for one before/after margin."""

    identity: str
    before_tv: Fraction
    after_tv: Fraction


@dataclass(frozen=True)
class RobustSeparation:
    """Conditional exact separator gap and maximum admitted perturbation."""

    separator: Separator
    error_bound: Fraction
    gap: Fraction
    remains_infeasible: bool


def check_channel(
    result: ChannelResult, rows: tuple[Margin, ...], channel: Channel
) -> None:
    """Validate a channel against the exact captured identities and margins."""
    _validate(result.axes, rows)
    if rows != result.rows:
        raise ValueError("Panel identity or margin differs from the captured result")
    if (
        type(channel) is not Channel
        or type(channel.first) is not Fraction
        or type(channel.second) is not Fraction
        or not 0 <= channel.first <= 1
        or not 0 <= channel.second <= 1
    ):
        raise ValueError("Channel rows must be exact probabilities")
    if any(_output(channel, row.before) != row.after for row in rows):
        raise ValueError("Channel does not reproduce every represented margin")


def propagation_bound(channel: Channel, before_tv: Fraction) -> Fraction:
    """Bound output TV under a declared input TV bound for this channel."""
    if (
        type(channel) is not Channel
        or type(channel.first) is not Fraction
        or type(channel.second) is not Fraction
        or not 0 <= channel.first <= 1
        or not 0 <= channel.second <= 1
        or type(before_tv) is not Fraction
        or not 0 <= before_tv <= 1
    ):
        raise ValueError("Require a stochastic channel and exact TV bound")
    return abs(channel.first - channel.second) * before_tv


def robust_separation(
    result: ChannelResult, rows: tuple[Margin, ...], errors: tuple[MarginError, ...]
) -> RobustSeparation:
    """Test whether a separator survives the caller's per-cell TV envelope.

    The same unknown row-stochastic channel must apply to all true margins;
    error bounds and the source model are assumptions, not empirical evidence.
    """
    _validate(result.axes, rows)
    if rows != result.rows or result.separator is None:
        raise ValueError("Require the captured infeasible panel and its separator")
    sep = result.separator
    if _separator(rows, sep.coefficients, sep.input_target) != sep:
        raise ValueError("Separator differs from its represented inputs")
    if (
        type(errors) is not tuple
        or len(errors) != len(rows)
        or any(type(error) is not MarginError for error in errors)
    ):
        raise ValueError("Require one typed error declaration per source cell")
    mapping = {error.identity: error for error in errors}
    if len(mapping) != len(errors) or set(mapping) != {row.identity for row in rows}:
        raise ValueError("Error identities do not match the captured panel")
    if any(
        type(error.before_tv) is not Fraction
        or type(error.after_tv) is not Fraction
        or not 0 <= error.before_tv <= 1
        or not 0 <= error.after_tv <= 1
        for error in errors
    ):
        raise ValueError("TV errors must be exact probabilities")
    error_bound = sum(
        (
            abs(coef) * (mapping[key].before_tv + mapping[key].after_tv)
            for key, coef in sep.coefficients
        ),
        Fraction(),
    )
    gap = max(sep.lower - sep.value, sep.value - sep.upper, Fraction())
    return RobustSeparation(sep, error_bound, gap, gap > error_bound)
