"""Finite joint land-use fibers with optional independently qualified proxies."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class History:
    """One named five-class pair and a single shared observation error."""

    identity: str
    old: tuple[Fraction, Fraction, Fraction, Fraction, Fraction]
    new: tuple[Fraction, Fraction, Fraction, Fraction, Fraction]
    shared_error: Fraction


@dataclass(frozen=True)
class ContrastBounds:
    """Exact finite-fiber extrema and their attaining history identities."""

    abandonment: tuple[Fraction, Fraction]
    substitution: tuple[Fraction, Fraction]
    cultivation: tuple[Fraction, Fraction]
    witnesses: tuple[tuple[str, ...], ...]


def _observation(
    state: tuple[Fraction, ...], error: Fraction
) -> tuple[Fraction, Fraction]:
    """Return cereal and combined pasture/natural channels with one shared error."""
    return state[0] + error, state[2] + state[4] + error


def bounds(
    histories: tuple[History, ...],
    observed_old: tuple[Fraction, Fraction],
    observed_new: tuple[Fraction, Fraction],
    *,
    natural_proxy: tuple[Fraction, Fraction] | None = None,
    other_crop_proxy: tuple[Fraction, Fraction] | None = None,
) -> ContrastBounds | None:
    """Enumerate joint histories; proxy values are assumed independently qualified."""
    if (
        not isinstance(histories, tuple)
        or not histories
        or any(not isinstance(h, History) for h in histories)
    ):
        raise ValueError("a nonempty finite history family is required")
    for values in (observed_old, observed_new, natural_proxy, other_crop_proxy):
        if values is not None and (
            not isinstance(values, tuple)
            or len(values) != 2
            or any(type(v) is not Fraction for v in values)
        ):
            raise ValueError("two exact values are required for each supplied channel")
    if observed_old is None or observed_new is None:
        raise ValueError("both observed periods are required")
    if any(
        proxy is not None and any(not 0 <= value <= 1 for value in proxy)
        for proxy in (natural_proxy, other_crop_proxy)
    ):
        raise ValueError("proxy cover values must lie in the unit interval")
    seen: set[str] = set()
    admissible: list[tuple[str, tuple[Fraction, Fraction, Fraction]]] = []
    for h in histories:
        if (
            type(h.identity) is not str
            or not h.identity
            or h.identity != h.identity.strip()
            or h.identity in seen
            or type(h.shared_error) is not Fraction
            or any(
                not isinstance(v, tuple)
                or len(v) != 5
                or any(type(x) is not Fraction or not 0 <= x <= 1 for x in v)
                or sum(v, Fraction()) != 1
                for v in (h.old, h.new)
            )
        ):
            raise ValueError(
                "unique names and closed nonnegative five-class states required"
            )
        seen.add(h.identity)
        if (
            _observation(h.old, h.shared_error) != observed_old
            or _observation(h.new, h.shared_error) != observed_new
        ):
            continue
        if natural_proxy is not None and (h.old[4], h.new[4]) != natural_proxy:
            continue
        if other_crop_proxy is not None and (h.old[1], h.new[1]) != other_crop_proxy:
            continue
        dn = h.new[4] - h.old[4]
        do = h.new[1] - h.old[1]
        da = h.new[0] + h.new[1] - h.old[0] - h.old[1]
        admissible.append((h.identity, (dn, do, da)))
    if not admissible:
        return None
    lows = tuple(min(h[1][i] for h in admissible) for i in range(3))
    highs = tuple(max(h[1][i] for h in admissible) for i in range(3))
    witnesses = tuple(
        tuple(h[0] for h in admissible if h[1][i] == bound)
        for i in range(3)
        for bound in (lows[i], highs[i])
    )
    return ContrastBounds(
        (lows[0], highs[0]), (lows[1], highs[1]), (lows[2], highs[2]), witnesses
    )


def cereal_share(cereal: Fraction, relative_productivity: Fraction) -> Fraction:
    """Evaluate the stated normalized two-category nonlinear pollen response."""
    if (
        type(cereal) is not Fraction
        or not 0 <= cereal <= 1
        or type(relative_productivity) is not Fraction
        or relative_productivity <= 0
    ):
        raise ValueError("unit cereal cover and positive productivity required")
    return (
        relative_productivity * cereal / (relative_productivity * cereal + 1 - cereal)
    )
