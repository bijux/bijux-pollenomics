"""Account for explicitly reviewed physical horizons without combining measurements."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import MAX_EMAX, MIN_EMIN, Context, Decimal, localcontext
import math
from typing import Any

from .records import DatasetRecords, reported_depth, source_depth_units


@dataclass(frozen=True)
class HorizonBinding:
    """Caller-reviewed source mapping; a reference does not authenticate its claim."""

    dataset_id: str
    sample_id: str
    physical_core_id: str
    physical_horizon_id: str
    source_depth_unit: str
    depth_offset: float | None
    evidence_reference: str


def _aligned_depth(depth: int | float, offset: int | float) -> tuple[int | float, str]:
    """Add represented decimals exactly, independently of ambient context."""
    left, right = Decimal(str(depth)), Decimal(str(offset))
    exponent = min(int(left.as_tuple().exponent), int(right.as_tuple().exponent))
    precision = max(1, max(left.adjusted(), right.adjusted()) - exponent + 2)
    with localcontext(Context(prec=precision, Emax=MAX_EMAX, Emin=MIN_EMIN)):
        exact = left + right
    try:
        numeric = (
            depth + offset
            if type(depth) is int and type(offset) is int
            else float(exact)
        )
        finite = math.isfinite(numeric)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError("A finite source depth is required for a combined axis")
    return numeric, str(exact)


def splice_horizons(
    records: dict[str, DatasetRecords], bindings: tuple[HorizonBinding, ...]
) -> dict[str, Any]:
    """Retain source IDs and count each declared physical horizon once.

    Callers must qualify the original-core mapping and offsets independently.
    This function verifies their represented consistency, leaves measurement
    disagreements unresolved and never selects a chronology or fills a hiatus.
    Decimal tokens describe the admitted numeric values, not original JSON
    lexemes that may already have been rounded when parsed.
    """
    expected = {
        (dataset, sample)
        for dataset, record in records.items()
        for sample in record.samples
    }
    if not expected or not bindings:
        raise ValueError("A nonempty source roster and horizon mapping are required")
    keys = [(row.dataset_id, row.sample_id) for row in bindings]
    if len(set(keys)) != len(keys) or set(keys) != expected:
        raise ValueError("Horizon mapping differs from the exact source sample roster")
    if len({record.dataset["site_id"] for record in records.values()}) != 1:
        raise ValueError("A core splice must remain inside one declared source site")
    units = {row.source_depth_unit for row in bindings}
    if len(units) != 1 or not all(
        isinstance(unit, str) and unit.strip() == unit and bool(unit) for unit in units
    ):
        raise ValueError("One explicit common source depth unit is required")
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in bindings:
        if any(
            not isinstance(value, str) or not value.strip()
            for value in (
                row.physical_core_id,
                row.physical_horizon_id,
                row.evidence_reference,
            )
        ):
            raise ValueError("Core, horizon and evidence reference are required")
        offset = row.depth_offset
        if offset is None or type(offset) not in (int, float):
            raise ValueError("A finite documented depth offset is required")
        try:
            finite_offset = math.isfinite(offset)
        except OverflowError:
            finite_offset = False
        if not finite_offset:
            raise ValueError("A finite documented depth offset is required")
        record = records[row.dataset_id]
        declared = source_depth_units(record.samples[row.sample_id])
        if declared and declared != source_depth_units(
            {"source_depth_unit": row.source_depth_unit}
        ):
            raise ValueError(
                "Horizon mapping contradicts an explicit source depth unit"
            )
        depth = reported_depth(record.samples[row.sample_id])
        if depth is None:
            raise ValueError("A finite source depth is required for a combined axis")
        numeric, decimal = _aligned_depth(depth, offset)
        groups[(row.physical_core_id, row.physical_horizon_id)].append(
            {
                "dataset_id": row.dataset_id,
                "sample_id": row.sample_id,
                "source_depth": depth,
                "depth_offset": offset,
                "aligned_depth": numeric,
                "aligned_depth_decimal": decimal,
                "evidence_reference": row.evidence_reference,
            }
        )
    horizons = []
    for (core, horizon), members in sorted(groups.items()):
        if len({Decimal(member["aligned_depth_decimal"]) for member in members}) != 1:
            raise ValueError(
                "One declared physical horizon has conflicting aligned depths"
            )
        vectors = [
            records[member["dataset_id"]].vector(member["sample_id"], pollen_only=True)
            for member in members
        ]
        horizons.append(
            {
                "physical_core_id": core,
                "physical_horizon_id": horizon,
                "aligned_depth": members[0]["aligned_depth"],
                "aligned_depth_decimal": members[0]["aligned_depth_decimal"],
                "source_depth_unit": next(iter(units)),
                "members": members,
                "supported_layer_contribution": 1,
                "measurement_status": "matching_literal_vectors"
                if vectors[0] and all(vector == vectors[0] for vector in vectors)
                else "measurement_reconciliation_required",
            }
        )
    return {
        "source_samples": len(expected),
        "supported_layers": len(horizons),
        "horizons": horizons,
        "scope": "Consistency of caller-reviewed core/horizon bindings; no physical evidence authenticated, measurements pooled, ages selected or gaps filled.",
    }
