"""Conditional common-event ages under dated materials and termini."""

from fractions import Fraction

from ..common_horizon import MaterialSupport, common_horizon
from ..mixture_moments import Interval


def event_support_with_termini(
    materials: tuple[MaterialSupport, ...],
    *,
    terminus_post_quem: Fraction | None = None,
    terminus_ante_quem: Fraction | None = None,
) -> tuple[Interval, ...]:
    """Intersect material-derived event ages with inclusive calendar termini.

    All values use one declared calendar coordinate increasing forward in time.
    A post-quem terminus is a lower bound, and an ante-quem terminus an upper
    bound. Materials use measured time = event time + material offset. Source
    relationships, independent offset boxes and inclusive boundaries must be
    qualified externally; no geographic proximity or source linkage is inferred.
    """
    for value in (terminus_post_quem, terminus_ante_quem):
        if value is not None and type(value) is not Fraction:
            raise ValueError("termini must be exact calendar values or absent")
    material_support = common_horizon(materials)
    if (
        terminus_post_quem is not None
        and terminus_ante_quem is not None
        and terminus_post_quem > terminus_ante_quem
    ):
        return ()
    result = []
    for branch in material_support:
        lower = (
            branch.lower
            if terminus_post_quem is None
            else max(branch.lower, terminus_post_quem)
        )
        upper = (
            branch.upper
            if terminus_ante_quem is None
            else min(branch.upper, terminus_ante_quem)
        )
        if lower <= upper:
            result.append(Interval(lower, upper))
    return tuple(result)
