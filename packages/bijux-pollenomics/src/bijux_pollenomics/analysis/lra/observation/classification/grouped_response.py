"""Conditional comparison of grouping and positive response correction."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class GroupingComparison:
    """Corrected group proportions under two explicitly specified operations."""

    corrected_then_grouped: Fraction
    grouped_then_corrected: Fraction


def compare_grouping(
    group_counts: tuple[Fraction, ...],
    group_responses: tuple[Fraction, ...],
    *,
    other_count: Fraction,
    other_response: Fraction,
    group_response: Fraction,
) -> GroupingComparison:
    """Compare normalized inverse-response corrections for a two-group panel.

    Counts share one observed pollen sum; every response is supplied and
    strictly positive. In particular, the group response is never inferred
    from its members. This conditional linear model is not an LRA validation.
    """
    if (
        not group_counts
        or len(group_counts) != len(group_responses)
        or any(type(v) is not Fraction or v < 0 for v in (*group_counts, other_count))
        or any(
            type(v) is not Fraction or v <= 0
            for v in (*group_responses, other_response, group_response)
        )
        or sum(group_counts, other_count) == 0
    ):
        raise ValueError(
            "nonnegative exact counts and positive supplied responses required"
        )
    ungrouped = sum(
        (
            count / response
            for count, response in zip(group_counts, group_responses, strict=True)
        ),
        Fraction(),
    )
    grouped = sum(group_counts, Fraction()) / group_response
    other = other_count / other_response
    return GroupingComparison(
        ungrouped / (ungrouped + other), grouped / (grouped + other)
    )
