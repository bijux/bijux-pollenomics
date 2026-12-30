"""Outcome-free arithmetic checks for the predeclared predictive coverage gate."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from fractions import Fraction
import json
import math

from ..contracts import AcceptanceCell
from ..prediction_product import SixCellPredictionProduct
from ..prediction_product.receipt import units


def coverage_feasibility(product: SixCellPredictionProduct) -> list[dict[str, object]]:
    """Describe the hit grid conditional on the pairs admitted before reading outcomes."""
    receipts = json.loads(product.canonical_product_json)["rows"]
    rows = {
        (
            receipt["protocol_id"],
            receipt["cell_id"],
            row.fold_id,
            row.record_id,
            row.model_id,
        ): row
        for receipt, row in zip(receipts, product.outcome_free_rows, strict=True)
    }
    diagnostics: list[dict[str, object]] = []
    for protocol in product.protocols:
        sites = {site.record_id: site for site in protocol.scope.sites}
        for cell in protocol.policy.cells:
            included: Counter[str] = Counter()
            exclusions: list[dict[str, str]] = []
            missing_intervals: list[dict[str, str]] = []
            for fold_id, record_id in units(protocol.protocol_id, protocol.scope):
                site = sites[record_id]
                if cell.subgroup != "all" and cell.subgroup not in site.strata:
                    continue
                key = (protocol.protocol_id, cell.cell_id, fold_id, record_id)
                model = rows[(*key, cell.model_id)]
                baseline = rows[(*key, cell.baseline_id)]
                unit = {
                    "fold_id": fold_id,
                    "record_id": record_id,
                    "group_id": site.group_id,
                }
                if model.status != "predicted" or baseline.status != "predicted":
                    exclusions.append(
                        {
                            **unit,
                            "model_status": model.status,
                            "baseline_status": baseline.status,
                        }
                    )
                    continue
                included[site.group_id] += 1
                if model.interval is None:
                    missing_intervals.append(unit)
            diagnostics.append(
                {
                    "protocol_id": protocol.protocol_id,
                    "cell_id": cell.cell_id,
                    "known_exclusions": exclusions,
                    "missing_model_intervals": missing_intervals,
                    **coverage_lattice(cell, included, len(protocol.scope.taxa)),
                }
            )
    return diagnostics


def coverage_lattice(
    cell: AcceptanceCell, group_sizes: Mapping[str, int], taxon_count: int
) -> dict[str, object]:
    """Check a necessary grid condition without assuming independent taxon hits."""
    group_count = len(group_sizes)
    denominators = {
        group: size * group_count * taxon_count for group, size in group_sizes.items()
    }
    nominal = Fraction(str(cell.nominal_predictive_coverage))
    tolerance = Fraction(str(cell.coverage_tolerance))
    lower, upper = (
        max(Fraction(0), nominal - tolerance),
        min(Fraction(1), nominal + tolerance),
    )
    denominator = math.lcm(*denominators.values()) if denominators else None
    intersects = denominator is not None and math.ceil(
        lower * denominator
    ) <= math.floor(upper * denominator)
    return {
        "arithmetic_status": (
            "no_predicted_pairs"
            if denominator is None
            else "lattice_point_in_gate"
            if intersects
            else "no_lattice_point_in_gate"
        ),
        "gate_inclusive": [str(lower), str(upper)],
        "lattice_denominator": denominator,
        "group_weights": [
            {
                "group_id": group,
                "pair_count": group_sizes[group],
                "per_taxon_hit_weight": str(Fraction(1, denominators[group])),
            }
            for group in sorted(group_sizes)
        ],
        "taxon_count": taxon_count,
        "outcome_dependent_exclusions_applied": False,
        "distributional_attainability": "not_assessed",
    }
