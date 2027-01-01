"""Minimum interregional transfer for a complete finite movement graph."""

from __future__ import annotations

from fractions import Fraction


def minimum_transfer(
    before: tuple[Fraction, ...], after: tuple[Fraction, ...]
) -> tuple[Fraction, tuple[tuple[int, int, Fraction], ...]]:
    """Return a balanced minimum-flow witness for disjoint regional totals."""
    if (
        not before
        or len(before) != len(after)
        or any(not isinstance(v, Fraction) or v < 0 for v in (*before, *after))
    ):
        raise ValueError(
            "Regional areas must be nonnegative exact fractions on one axis"
        )
    if sum(before) != sum(after):
        raise ValueError("Balanced transfer requires equal national totals")
    surplus = [
        [i, before[i] - after[i]] for i in range(len(before)) if before[i] > after[i]
    ]
    deficit = [
        [i, after[i] - before[i]] for i in range(len(before)) if after[i] > before[i]
    ]
    rows: list[tuple[int, int, Fraction]] = []
    i = j = 0
    while i < len(surplus) and j < len(deficit):
        source, available = surplus[i]
        target, required = deficit[j]
        assert isinstance(source, int) and isinstance(target, int)
        assert isinstance(available, Fraction) and isinstance(required, Fraction)
        amount = min(available, required)
        rows.append((source, target, amount))
        surplus[i][1] = available - amount
        deficit[j][1] = required - amount
        if not surplus[i][1]:
            i += 1
        if not deficit[j][1]:
            j += 1
    return sum((row[2] for row in rows), Fraction()), tuple(rows)


def transfer_with_removal(
    before: tuple[Fraction, ...], after: tuple[Fraction, ...]
) -> tuple[Fraction, Fraction, tuple[tuple[int, int, Fraction], ...]]:
    """Minimize transfer when net decline may leave through an explicit sink.

    The sink is the index immediately after the regional axis and is not a
    historical claim about where removal occurred.
    """
    if (
        not before
        or len(before) != len(after)
        or any(not isinstance(v, Fraction) or v < 0 for v in (*before, *after))
    ):
        raise ValueError(
            "Regional areas must be nonnegative exact fractions on one axis"
        )
    removed = sum(before, Fraction()) - sum(after, Fraction())
    if removed < 0:
        raise ValueError("A net increase requires an explicit creation source")
    _, flows = minimum_transfer((*before, Fraction()), (*after, removed))
    sink = len(before)
    regional = sum(
        (amount for _, destination, amount in flows if destination != sink), Fraction()
    )
    return regional, removed, flows
