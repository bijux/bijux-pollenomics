"""Exact taxon and spatial cancellation on one declared matched cohort."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import TypedDict

from .taxon_contraction import contract_taxa


@dataclass(frozen=True)
class CellTransition:
    """One matched grid cell and its positive represented area weight."""

    before: Mapping[str, Fraction]
    after: Mapping[str, Fraction]
    weight: Fraction


class CellDirection(TypedDict):
    """Represented taxon signs and area weight for one matched cell and group."""

    weight: Fraction
    positive: Fraction
    negative: Fraction


class GroupAttribution(TypedDict):
    """Area-weighted positive and negative grouped changes before normalization."""

    positive: Fraction
    negative: Fraction
    spatial_cancellation: Fraction


class Attribution(TypedDict):
    """Exact weighted L1 resolutions and their unequal-total correction."""

    grid_ids: tuple[str, ...]
    total_weight: Fraction
    mean_taxon_l1: Fraction
    mean_group_l1: Fraction
    aggregated_group_l1: Fraction
    within_group_cancellation: Fraction
    spatial_cancellation: Fraction
    mean_closure_residual: Fraction
    gross_half_l1: Fraction
    closure_correction: Fraction
    paired_exchange: Fraction
    groups: dict[str, GroupAttribution]
    cell_groups: dict[str, dict[str, CellDirection]]


def attribute_cancellation(
    cells: Mapping[str, CellTransition], groups: Mapping[str, Sequence[str]]
) -> Attribution:
    """Decompose two keyed resolutions without assuming equal closure totals.

    Fractions represent declared inputs exactly; this does not establish source
    values, floating-point enclosure, area-model validity or ecological change.
    """
    if not cells or any(type(key) is not str or not key for key in cells):
        raise ValueError("A nonempty keyed cell cohort is required")
    if any(
        not isinstance(cell, CellTransition)
        or type(cell.weight) is not Fraction
        or cell.weight <= 0
        for cell in cells.values()
    ):
        raise ValueError("Every cell requires a positive exact weight")
    ordered = sorted(cells)
    results = {
        key: contract_taxa(dict(cells[key].before), dict(cells[key].after), groups)
        for key in ordered
    }
    total = sum((cells[key].weight for key in ordered), Fraction())
    mean_taxon = (
        sum(
            (cells[key].weight * results[key]["taxon_l1"] for key in ordered),
            Fraction(),
        )
        / total
    )
    mean_group = (
        sum(
            (cells[key].weight * results[key]["group_l1"] for key in ordered),
            Fraction(),
        )
        / total
    )
    within = (
        sum(
            (cells[key].weight * results[key]["cancellation"] for key in ordered),
            Fraction(),
        )
        / total
    )
    net = (
        sum(
            (cells[key].weight * results[key]["closure_residual"] for key in ordered),
            Fraction(),
        )
        / total
    )
    attributed: dict[str, GroupAttribution] = {}
    cell_groups: dict[str, dict[str, CellDirection]] = {}
    for group in groups:
        cell_groups[group] = {
            key: {
                "weight": cells[key].weight,
                "positive": results[key]["groups"][group]["positive"],
                "negative": results[key]["groups"][group]["negative"],
            }
            for key in ordered
        }
        changes = [
            (cells[key].weight, results[key]["groups"][group]["signed"])
            for key in ordered
        ]
        positive = sum(
            (weight * max(change, Fraction()) for weight, change in changes), Fraction()
        )
        negative = sum(
            (weight * max(-change, Fraction()) for weight, change in changes),
            Fraction(),
        )
        attributed[group] = {
            "positive": positive,
            "negative": negative,
            "spatial_cancellation": min(positive, negative),
        }
    aggregate = (
        sum(
            (
                abs(value["positive"] - value["negative"])
                for value in attributed.values()
            ),
            Fraction(),
        )
        / total
    )
    spatial = (
        sum(
            (value["spatial_cancellation"] for value in attributed.values()), Fraction()
        )
        / total
    )
    gross = aggregate / 2
    correction = abs(net) / 2
    exchange = gross - correction
    if (
        mean_taxon - mean_group != 2 * within
        or mean_group - aggregate != 2 * spatial
        or sum((v["positive"] - v["negative"] for v in attributed.values()), Fraction())
        != net * total
        or exchange < 0
    ):
        raise ArithmeticError("Cancellation decomposition is inconsistent")
    return {
        "grid_ids": tuple(ordered),
        "total_weight": total,
        "mean_taxon_l1": mean_taxon,
        "mean_group_l1": mean_group,
        "aggregated_group_l1": aggregate,
        "within_group_cancellation": within,
        "spatial_cancellation": spatial,
        "mean_closure_residual": net,
        "gross_half_l1": gross,
        "closure_correction": correction,
        "paired_exchange": exchange,
        "groups": attributed,
        "cell_groups": cell_groups,
    }
