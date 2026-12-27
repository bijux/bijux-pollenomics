"""Resolve original Secale cells only after the maintained ABBO anchor agrees."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.chronology.source_support import (
    _unit_contradiction,
)

from ...pollen_reconstruction.abborrtjarnen_source_counts.comparison import (
    compare_tables,
    depth_key,
    scaled_depth,
)
from ...pollen_reconstruction.abborrtjarnen_source_counts.sources import (
    AXES,
    NativeSample,
    classify_token,
)
from ...swedish_source_use.neotoma_json import decode_neotoma_source
from ...swedish_source_use.purposes import CEREAL_OBSERVABILITY
from .original import OriginalReportingSource


def compare_original_cereal(
    original: OriginalReportingSource, product: dict[str, Any]
) -> dict[str, Any]:
    """Compare a literal channel, not an approved cereal sum or physical core.

    Product must be obtained through the fresh named count/metadata collector.
    Its input object is not independently authenticated by this pure projection.
    The five-axis precondition is reused unchanged before any new cell claim.
    """
    if product["source_use"]["purpose"] != CEREAL_OBSERVABILITY:
        raise ValueError("A fresh observability count assessment is required")
    if original.result.plan.purpose != CEREAL_OBSERVABILITY:
        raise ValueError("Original source purpose differs")
    dataset = "neotoma:dataset:19913"
    if dataset not in product["source_use"]["metadata_authorities"]:
        raise ValueError(
            "Original comparison requires separately authorized native metadata"
        )
    owners = [row for row in product["samples"] if row["dataset_id"] == dataset]
    if len(owners) != 107 or len({row["sample_id"] for row in owners}) != 107:
        raise ValueError("The complete native ABBO sample roster is required")
    axes = {axis.native_id: axis for axis in AXES}
    selected: dict[str, dict[int, int]] = {row["sample_id"]: {} for row in owners}
    for row in product["observations"]:
        if row["dataset_id"] != dataset:
            continue
        taxon = row["source_taxon_id"]
        if taxon not in {*axes, 3926}:
            continue
        if (
            row["sample_id"] not in selected
            or row["source_use_status"] != "permitted"
            or row["native_pollen_status"] != "literal_source_pollen"
            or row["source_unit"] != "NISP"
            or row["reader_count_status"] != "count_candidate"
            or row["exact_integer"] is None
            or row["source_reported_name"]
            != (axes[taxon].name if taxon in axes else "Secale cereale")
        ):
            raise ValueError("Native source comparison identity or count differs")
        values = selected[row["sample_id"]]
        if taxon in values:
            raise ValueError("Repeated native comparison cell cannot be pooled")
        token = row["exact_integer"]
        if not isinstance(token, str) or not token.isascii() or not token.isdecimal():
            raise ValueError("Native source count is not an exact integer token")
        values[taxon] = int(token)
    native = []
    for row in owners:
        if (
            row["site_id"] != "neotoma:site:13338"
            or row["collection_unit_id"] != "neotoma:collection-unit:14910"
            or row["source_use_status"] != "permitted"
            or row["source_sample_support"] is None
        ):
            raise ValueError("Native source owner or depth-use authority differs")
        support = decode_neotoma_source(row["source_sample_support"].encode())
        units = {}
        for field in ("depthunits", "depthunit", "depth_unit", "depth_units"):
            envelope = support.get(field)
            if envelope is None:
                continue
            if (
                not isinstance(envelope, dict)
                or type(envelope.get("present")) is not bool
                or "value" not in envelope
                or (envelope["present"] is False and envelope["value"] is not None)
            ):
                raise ValueError("Native depth-unit presence envelope differs")
            if envelope["present"]:
                units[field] = envelope["value"]
        if _unit_contradiction({"source_payload": units}):
            raise ValueError(
                "Explicit native depth unit contradicts the factor100 comparison"
            )
        depth = support["depth"]
        value = depth["value"]
        if depth["present"] is not True or type(value) not in (int, Decimal):
            raise ValueError("Native source depth is not an exact reported number")
        exact = Decimal(value)
        if not exact.is_finite():
            raise ValueError("Native source depth is not finite")
        values = selected[row["sample_id"]]
        native.append(
            NativeSample(
                int(row["sample_id"].rsplit(":", 1)[1]),
                exact,
                {
                    axis.name: values[axis.native_id]
                    for axis in AXES
                    if axis.native_id in values
                },
            )
        )
    captured = original.result.value
    anchor = captured["anchor"]
    check = compare_tables(
        anchor, tuple(native), expected_samples=107, expected_reported=527
    )
    if check["status"] != "reported_counts_match":
        raise ValueError("Maintained original/native anchor correspondence refused")
    by_depth = {
        scaled_depth(row.depth_m): (row, token)
        for row, token in zip(anchor.rows, captured["secale_tokens"], strict=True)
    }
    rows = []
    for sample in sorted(native, key=lambda item: (item.depth, item.sample_id)):
        row, token = by_depth[sample.depth]
        status, value, reason = classify_token(token)
        current = selected[f"neotoma:sample:{sample.sample_id}"].get(3926)
        if current is not None and (value is None or current != value):
            raise ValueError("Original/native literal Secale measurements conflict")
        rows.append(
            {
                "sample_id": f"neotoma:sample:{sample.sample_id}",
                "dataset_id": dataset,
                "native_taxon_id": 3926,
                "original_row_index": row.index,
                "original_depth_token": row.depth_token,
                "native_depth_rational": depth_key(sample.depth),
                "original_token": token,
                "original_status": status,
                "original_value": value,
                "invalid_reason": reason,
                "native_status": "unreported"
                if current is None
                else "recorded_zero"
                if current == 0
                else "recorded_positive",
                "native_value": current,
                "scope": "source-cell correspondence; no implicit zero, scientific identification, age or core admission",
            }
        )
    original.assert_unchanged()
    return {
        "anchor": check,
        "rows": rows,
        "original_status_counts": dict(Counter(row["original_status"] for row in rows)),
        "resolved_original_zeros": sum(
            row["native_status"] == "unreported"
            and row["original_status"] == "explicit_zero"
            for row in rows
        ),
        "period_scope": "not_assessed_no_new_age_authority",
    }
