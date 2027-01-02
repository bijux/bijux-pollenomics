"""Exact two-taxon cover bounds under joint productivity constraints."""

from fractions import Fraction

Q = Fraction


def cover_from_pollen(pollen: Q, cereal_ppe: Q, other_ppe: Q) -> Q:
    """Invert one normalized positive-productivity, two-taxon response."""
    if (
        any(type(v) is not Q for v in (pollen, cereal_ppe, other_ppe))
        or not 0 <= pollen <= 1
        or cereal_ppe <= 0
        or other_ppe <= 0
    ):
        raise ValueError(
            "normalized exact pollen and positive exact productivity required"
        )
    denominator = cereal_ppe * (1 - pollen) + other_ppe * pollen
    return pollen * other_ppe / denominator


def correlated_and_box_bounds(pollen: Q) -> tuple[tuple[Q, Q], tuple[Q, Q]]:
    """Return diagonal u=v and independent box [1,2]² cover extrema."""
    diagonal_low = cover_from_pollen(pollen, Q(1), Q(1))
    diagonal_high = cover_from_pollen(pollen, Q(2), Q(2))
    box_low = cover_from_pollen(pollen, Q(2), Q(1))
    box_high = cover_from_pollen(pollen, Q(1), Q(2))
    return (diagonal_low, diagonal_high), (box_low, box_high)


def change_bounds_for_drift(budget: Q) -> tuple[Q, Q]:
    """Bound new-minus-old cover over one nested positive PPE ratio family.

    Old p=1/2 and ratio 1; new p=2/3 and ratio 1 <= u/v <= 1+budget,
    where budget is exactly in [0,1]. One fixed synthetic site has weight 1.
    """
    if type(budget) is not Q or not 0 <= budget <= 1:
        raise ValueError("an exact drift budget in [0, 1] is required")
    old = cover_from_pollen(Q(1, 2), Q(1), Q(1))
    return (
        cover_from_pollen(Q(2, 3), 1 + budget, Q(1)) - old,
        cover_from_pollen(Q(2, 3), Q(1), Q(1)) - old,
    )
