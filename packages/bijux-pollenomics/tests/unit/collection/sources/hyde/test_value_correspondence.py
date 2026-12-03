"""Declared-grid values must agree with their reported parsed source cells."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.hyde import aggregate_layer, compare_layers
from bijux_pollenomics.collection.sources.quarantine import IntakeRefusal

from .fixtures import write_layer


@pytest.mark.parametrize(
    "updates",
    [
        {"values": (0.75, 0.5, None, 1.0)},
        {"values": (0.0, 0.5, 0.0, 1.0)},
        {"source_values": (0.75, 0.5, -9999, 1)},
        {"nodata_value": None},
    ],
)
def test_replaced_layers_refuse_inconsistent_source_values(
    tmp_path: Path, declared_payload: dict[str, Any], updates: dict[str, Any]
) -> None:
    layer = write_layer(tmp_path, declared_payload)
    with pytest.raises(IntakeRefusal, match="value_source_mismatch"):
        replace(layer, **updates)


@pytest.mark.parametrize("field", ["values", "source_values", "land_fractions"])
def test_mutable_cell_sequences_are_refused(
    tmp_path: Path, declared_payload: dict[str, Any], field: str
) -> None:
    layer = write_layer(tmp_path, declared_payload)
    mutable: dict[str, Any] = {field: list(getattr(layer, field))}
    with pytest.raises(IntakeRefusal, match="cell_sequence_invalid"):
        replace(layer, **mutable)


@pytest.mark.parametrize("nodata", [0, 1, 2, True])
def test_direct_layer_does_not_admit_invalid_missing_sentinel(
    tmp_path: Path, declared_payload: dict[str, Any], nodata: object
) -> None:
    layer = write_layer(tmp_path, declared_payload)
    with pytest.raises(IntakeRefusal, match="nodata_overlaps_valid_domain|non_finite"):
        replace(layer, nodata_value=cast(Any, nodata))


def test_sentinel_impostors_cannot_bypass_source_numeric_validation(
    tmp_path: Path, declared_payload: dict[str, Any]
) -> None:
    class SentinelImpostor:
        def __eq__(self, other: object) -> bool:
            return True

    layer = write_layer(tmp_path, declared_payload)
    for impostor in (Decimal("-9999"), SentinelImpostor()):
        values: tuple[Any, ...] = (
            *layer.source_values[:2],
            impostor,
            layer.source_values[3],
        )
        with pytest.raises(IntakeRefusal, match="non_finite_number"):
            replace(layer, source_values=values)


def test_source_integer_is_compared_to_sentinel_before_float_rounding(
    tmp_path: Path, declared_payload: dict[str, Any]
) -> None:
    layer = write_layer(tmp_path, declared_payload)
    source = (*layer.source_values[:2], -9007199254740993, layer.source_values[3])
    with pytest.raises(IntakeRefusal, match="value_source_mismatch"):
        replace(layer, source_values=source, nodata_value=-9007199254740992.0)


def test_consistent_paired_edits_do_not_authenticate_source_hash(
    tmp_path: Path, declared_payload: dict[str, Any]
) -> None:
    layer = write_layer(tmp_path, declared_payload)
    altered = replace(
        layer,
        values=(0.75, *layer.values[1:]),
        source_values=(0.75, *layer.source_values[1:]),
    )
    before = aggregate_layer(layer, layer.grid.bounds)
    after = aggregate_layer(altered, altered.grid.bounds)
    assert before.source_sha256 == after.source_sha256
    assert (
        before.source_digest_scope
        == after.source_digest_scope
        == ("input_digest_asserted_not_reverified_by_aggregation")
    )
    assert before.value != after.value
    result = compare_layers(
        layer, altered, layer.grid.bounds, class_match_reference="synthetic"
    )
    assert result.value_difference != 0
