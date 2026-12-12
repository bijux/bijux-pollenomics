"""Exact represented-taxon aggregation and within-group cancellation."""

from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import TypedDict

from bijux_pollenomics.reporting.modeled_context.metric_families import EXACT_TAXON_KEYS

from .partition_check import check_partition


class GroupChange(TypedDict):
    """Signed taxon changes and their within-group cancellation."""

    positive: Fraction
    negative: Fraction
    signed: Fraction
    cancellation: Fraction


class Contraction(TypedDict):
    """Two L1 resolutions on the same exact represented taxon axis."""

    taxon_l1: Fraction
    group_l1: Fraction
    cancellation: Fraction
    closure_residual: Fraction
    groups: dict[str, GroupChange]


def contract_taxa(
    before: Mapping[str, Fraction],
    after: Mapping[str, Fraction],
    groups: Mapping[str, Sequence[str]],
) -> Contraction:
    """Compare source-taxon changes with one declared disjoint grouping.

    Inputs are exact represented covers; this does not normalize closure,
    impute a missing taxon, validate source values, or infer physical change.
    """
    check_partition(groups)
    axis = set(EXACT_TAXON_KEYS)
    if set(before) != axis or set(after) != axis:
        raise ValueError("Both dates require the complete source taxon axis")
    if any(
        type(value) is not Fraction or value < 0
        for values in (before, after)
        for value in values.values()
    ):
        raise ValueError("Taxon covers must be nonnegative exact fractions")
    changes = {key: after[key] - before[key] for key in EXACT_TAXON_KEYS}
    result: dict[str, GroupChange] = {}
    for name, taxa in groups.items():
        positive = sum((max(changes[t], Fraction()) for t in taxa), Fraction())
        negative = sum((max(-changes[t], Fraction()) for t in taxa), Fraction())
        result[name] = {
            "positive": positive,
            "negative": negative,
            "signed": positive - negative,
            "cancellation": min(positive, negative),
        }
    return {
        "taxon_l1": sum((abs(x) for x in changes.values()), Fraction()),
        "group_l1": sum((abs(x["signed"]) for x in result.values()), Fraction()),
        "cancellation": sum((x["cancellation"] for x in result.values()), Fraction()),
        "closure_residual": sum(changes.values(), Fraction()),
        "groups": result,
    }
