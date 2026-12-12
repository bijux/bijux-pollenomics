"""Exact conditional directional decomposition on declared cell identities."""

from collections.abc import Mapping, Sequence
from fractions import Fraction

from .classification import GROUPS


def decompose(
    rows: Sequence[tuple[str, Fraction, Mapping[str, Fraction]]],
) -> dict[str, object]:
    """Return exact positive, negative, signed and turnover terms.

    Inputs are already represented changes and area weights for one matched
    cohort. The identity does not establish source closure or actual land
    conversion, and no missing component or excluded cell is replaced by zero.
    """
    if not rows:
        raise ValueError("A nonempty matched cell cohort is required")
    ids = [row[0] for row in rows]
    if any(type(value) is not str or not value for value in ids) or len(
        set(ids)
    ) != len(ids):
        raise ValueError("Unique cell identities are required")
    if any(type(weight) is not Fraction or weight <= 0 for _, weight, _ in rows):
        raise ValueError("Positive exact represented area weights are required")
    if any(
        set(changes) != set(GROUPS)
        or any(type(value) is not Fraction for value in changes.values())
        for _, _, changes in rows
    ):
        raise ValueError("Every cell requires the same exact group axis")
    total = sum((weight for _, weight, _ in rows), Fraction())
    groups: dict[str, dict[str, Fraction]] = {}
    for group in GROUPS:
        positive = (
            sum(
                (
                    weight * max(changes[group], Fraction())
                    for _, weight, changes in rows
                ),
                Fraction(),
            )
            / total
        )
        negative = (
            sum(
                (
                    weight * max(-changes[group], Fraction())
                    for _, weight, changes in rows
                ),
                Fraction(),
            )
            / total
        )
        signed = (
            sum((weight * changes[group] for _, weight, changes in rows), Fraction())
            / total
        )
        groups[group] = {"positive": positive, "negative": negative, "signed": signed}
    within = (
        sum((row["positive"] + row["negative"] for row in groups.values()), Fraction())
        / 2
    )
    between = sum((abs(row["signed"]) for row in groups.values()), Fraction()) / 2
    cancellation = sum(
        (min(row["positive"], row["negative"]) for row in groups.values()), Fraction()
    )
    closure_residual = sum((row["signed"] for row in groups.values()), Fraction())
    return {
        "cell_ids": tuple(sorted(ids)),
        "groups": groups,
        "within": within,
        "between": between,
        "cancellation": cancellation,
        "closure_residual": closure_residual,
    }
