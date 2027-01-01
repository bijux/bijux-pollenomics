"""Finite joint seasonal source histories with exact nonnegative inputs."""

from dataclasses import dataclass
from fractions import Fraction

Pair = tuple[Fraction, Fraction]
Matrix = tuple[Pair, Pair]


@dataclass(frozen=True, slots=True)
class SeasonalHistory:
    """Two seasons by two source regions, with one common transport model."""

    identity: str
    cover: Matrix
    flowering: Matrix
    transport: Matrix


def _matrix(value: object, *, unit: bool) -> bool:
    return (
        isinstance(value, tuple)
        and len(value) == 2
        and all(
            isinstance(row, tuple)
            and len(row) == 2
            and all(
                type(x) is Fraction and x >= 0 and (not unit or x <= 1) for x in row
            )
            for row in value
        )
    )


def contributions(history: SeasonalHistory) -> tuple[Pair, Fraction]:
    """Sum seasonal K*f*v per source and across both sources."""
    if (
        not isinstance(history, SeasonalHistory)
        or type(history.identity) is not str
        or not history.identity
        or history.identity != history.identity.strip()
        or not _matrix(history.cover, unit=True)
        or not _matrix(history.flowering, unit=False)
        or not _matrix(history.transport, unit=False)
    ):
        raise ValueError("a named exact nonnegative seasonal history is required")
    totals = tuple(
        sum(
            (
                history.cover[t][s] * history.flowering[t][s] * history.transport[t][s]
                for t in range(2)
            ),
            Fraction(),
        )
        for s in range(2)
    )
    return (totals[0], totals[1]), totals[0] + totals[1]


def compatible(
    family: tuple[SeasonalHistory, ...],
    observed: Fraction,
    source: int,
    seasonal_measurement: Pair | None = None,
    *,
    target: str = "cover",
) -> tuple[Fraction, Fraction, tuple[str, ...], tuple[str, ...]] | None:
    """Bound source cover or deposition on one coupled finite observation fiber."""
    if (
        not isinstance(family, tuple)
        or not family
        or type(observed) is not Fraction
        or observed < 0
        or type(source) is not int
        or source not in (0, 1)
        or target not in ("cover", "deposition")
        or (
            seasonal_measurement is not None
            and (
                not isinstance(seasonal_measurement, tuple)
                or len(seasonal_measurement) != 2
                or any(type(x) is not Fraction or x < 0 for x in seasonal_measurement)
            )
        )
    ):
        raise ValueError(
            "finite hypotheses and exact nonnegative observations required"
        )
    seen: set[str] = set()
    accepted: list[tuple[str, Fraction]] = []
    for history in family:
        per_source, total = contributions(history)
        if history.identity in seen:
            raise ValueError("history identity must be unique")
        seen.add(history.identity)
        per_season = tuple(
            sum(
                (
                    history.cover[t][s]
                    * history.flowering[t][s]
                    * history.transport[t][s]
                    for s in range(2)
                ),
                Fraction(),
            )
            for t in range(2)
        )
        if total == observed and (
            seasonal_measurement is None or per_season == seasonal_measurement
        ):
            value = (
                (history.cover[0][source] + history.cover[1][source]) / 2
                if target == "cover"
                else per_source[source]
            )
            accepted.append((history.identity, value))
    if not accepted:
        return None
    lo, hi = min(v for _, v in accepted), max(v for _, v in accepted)
    return (
        lo,
        hi,
        tuple(k for k, v in accepted if v == lo),
        tuple(k for k, v in accepted if v == hi),
    )


def cereal_emission(
    density: Fraction,
    tillers: Fraction,
    duration: Fraction,
    weather: Fraction,
    varieties: tuple[tuple[Fraction, Fraction], ...],
    *,
    removed_before_flowering: bool,
) -> Fraction:
    """Evaluate a declared finite crop-emission factorization, not grain yield."""
    if (
        any(
            type(x) is not Fraction or x < 0
            for x in (density, tillers, duration, weather)
        )
        or type(removed_before_flowering) is not bool
        or not isinstance(varieties, tuple)
        or not varieties
        or any(
            not isinstance(row, tuple)
            or len(row) != 2
            or any(type(x) is not Fraction or x < 0 for x in row)
            for row in varieties
        )
        or sum((row[0] for row in varieties), Fraction()) != 1
        or any(row[1] > 1 for row in varieties)
    ):
        raise ValueError(
            "nonnegative factors and normalized flowering fractions required"
        )
    if removed_before_flowering:
        return Fraction()
    return (
        density
        * tillers
        * duration
        * weather
        * sum((w * f for w, f in varieties), Fraction())
    )
