"""Retain common-cell contrasts before independent aggregate rounding."""

from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.hyde import compare_layers
from bijux_pollenomics.collection.sources.quarantine import IntakeRefusal

from .fixtures import write_layer


def layers(
    tmp_path: Path, payload: dict[str, Any], quantity: str = "land_fraction"
) -> tuple[Any, Any]:
    left = deepcopy(payload)
    left["grid"].update(rows=1, columns=3)
    left["land_fractions"] = [[1, 1, 1]]
    left["values"] = [[0, 1, 0]]
    if quantity != "land_fraction":
        left["variable"].update(quantity=quantity, units="km2")
    right = deepcopy(left)
    right["values"] = [[1, 0, 1e-20]]
    return write_layer(tmp_path, left, "left.json"), write_layer(
        tmp_path, right, "right.json"
    )


@pytest.mark.parametrize("quantity", ["land_fraction", "area_km2"])
def test_common_support_contrast_survives_cancellation(
    tmp_path: Path, declared_payload: dict[str, Any], quantity: str
) -> None:
    left, right = layers(tmp_path, declared_payload, quantity)
    result = compare_layers(
        left, right, left.grid.bounds, class_match_reference="fixture:class"
    )
    assert result.left_common.value == result.right_common.value
    assert result.left_common.total == result.right_common.total
    residual = Fraction.from_float(1e-20)
    if quantity == "land_fraction":
        area = Fraction.from_float(left.grid.cell_bounds(0, 0).area_km2)
        assert result.value_difference == float(-residual / 3)
        assert result.total_difference == float(-residual * area)
    else:
        assert result.value_difference == result.total_difference == float(-residual)
    reverse = compare_layers(
        right, left, left.grid.bounds, class_match_reference="fixture:class"
    )
    assert reverse.value_difference == -result.value_difference
    assert reverse.total_difference == -result.total_difference


def test_unrepresentable_nonzero_difference_refuses(
    tmp_path: Path, declared_payload: dict[str, Any]
) -> None:
    left = deepcopy(declared_payload)
    left["grid"].update(rows=1, columns=3)
    left["land_fractions"] = [[1, 1, 1]]
    left["values"] = [[0, 1, 0]]
    right = deepcopy(left)
    right["values"] = [[1, 0, 5e-324]]
    a = write_layer(tmp_path, left, "underflow-left.json")
    b = write_layer(tmp_path, right, "underflow-right.json")
    with pytest.raises(IntakeRefusal, match="hyde_comparison_precision_loss"):
        compare_layers(a, b, a.grid.bounds, class_match_reference="fixture:class")


def test_excluded_cell_cannot_change_common_contrast(
    tmp_path: Path, declared_payload: dict[str, Any]
) -> None:
    left, right = layers(tmp_path, declared_payload)
    altered = deepcopy(declared_payload)
    altered["grid"].update(rows=1, columns=3)
    altered["land_fractions"] = [[1, 1, 1]]
    altered["values"] = [[1, 0, None]]
    missing = write_layer(tmp_path, altered, "missing.json")
    common = compare_layers(
        left, missing, left.grid.bounds, class_match_reference="fixture:class"
    )
    assert common.value_difference == common.total_difference == 0.0
    assert common.left_common.observed_cell_count == 2
    assert (
        compare_layers(
            left, right, left.grid.bounds, class_match_reference="fixture:class"
        ).value_difference
        < 0
    )
