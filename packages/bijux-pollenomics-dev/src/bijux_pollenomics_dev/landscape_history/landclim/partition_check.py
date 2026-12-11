"""Independent exact-binary checks for the operational LandClim partition."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction
from math import ulp

from bijux_pollenomics.reporting.modeled_context.metric_families import EXACT_TAXON_KEYS

_GROUP_NAMES = frozenset(
    {"conifers", "broadleaved_trees", "shrubs_heath", "non_cereal_herbs", "cereals"}
)


def check_partition(groups: Mapping[str, Sequence[str]]) -> None:
    """Require exactly one operational group for each published source taxon."""
    if set(groups) != set(_GROUP_NAMES) or any(
        not values for values in groups.values()
    ):
        raise ValueError("partition_groups_invalid")
    members = tuple(taxon for group in groups.values() for taxon in group)
    if (
        len(EXACT_TAXON_KEYS) != 31
        or len(set(EXACT_TAXON_KEYS)) != 31
        or len(members) != len(set(members))
        or set(members) != set(EXACT_TAXON_KEYS)
    ):
        raise ValueError("partition_taxa_invalid")
    if set(groups["cereals"]) != {"Cerealia.t", "Secale"}:
        raise ValueError("partition_cereals_invalid")


def _exact_sum(values: Sequence[float]) -> float:
    return float(
        sum((Fraction.from_float(float(value)) for value in values), Fraction())
    )


def check_partition_total(
    estimates: Mapping[str, float], components: Mapping[str, float]
) -> None:
    """Bound emitted group-total error by half an ulp per rounded component."""
    if set(components) != set(_GROUP_NAMES):
        raise ValueError("partition_result_axis_invalid")
    source = sum(
        (Fraction.from_float(float(estimates[taxon])) for taxon in EXACT_TAXON_KEYS),
        Fraction(),
    )
    emitted = sum(
        (Fraction.from_float(value) for value in components.values()), Fraction()
    )
    bound = sum(
        (Fraction.from_float(ulp(value)) / 2 for value in components.values()),
        Fraction(),
    )
    if abs(source - emitted) > bound:
        raise ValueError("partition_total_mismatch")


def check_classification(
    estimates: Mapping[str, float],
    groups: Mapping[str, Sequence[str]],
    result: Mapping[str, float | None],
) -> None:
    """Check binary64 outputs against exact source-value sums and ratio arithmetic.

    This checks a declared operational assignment, not the botanical validity of
    that assignment or the accuracy of source estimates.
    """
    check_partition(groups)
    if set(result) != set(_GROUP_NAMES) | {
        "tree_assigned",
        "other_non_tree",
        "non_tree",
        "source_OL",
        "source_AL",
        "cereal_share_non_tree",
    }:
        raise ValueError("partition_result_axis_invalid")
    expected = {
        name: _exact_sum([estimates[taxon] for taxon in members])
        for name, members in groups.items()
    }
    for name, value in expected.items():
        if result.get(name) != value:
            raise ValueError("partition_component_mismatch")
    check_partition_total(estimates, expected)
    tree = _exact_sum([expected["conifers"], expected["broadleaved_trees"]])
    other = _exact_sum([expected["shrubs_heath"], expected["non_cereal_herbs"]])
    non_tree = _exact_sum(
        [expected["shrubs_heath"], expected["non_cereal_herbs"], expected["cereals"]]
    )
    if (
        result.get("tree_assigned") != tree
        or result.get("other_non_tree") != other
        or result.get("non_tree") != non_tree
        or result.get("source_OL") != estimates["OL"]
        or result.get("source_AL") != estimates["AL"]
    ):
        raise ValueError("partition_aggregate_mismatch")
    if non_tree == 0:
        if result.get("cereal_share_non_tree") is not None:
            raise ValueError("partition_ratio_undefined")
    else:
        numerator = float(Fraction.from_float(expected["cereals"]) * 100)
        share = float(Fraction.from_float(numerator) / Fraction.from_float(non_tree))
        if result.get("cereal_share_non_tree") != share:
            raise ValueError("partition_ratio_mismatch")
