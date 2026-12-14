"""Exact finite common-mask controls and retained BOKE geometry."""

from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mask import (
    mask_extremes,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
SOURCE = (
    ROOT / "reports/science/pollen-reconstruction/spatial-field-forward/result.json"
)


def test_boke_four_bearings_and_full_support() -> None:
    raw = SOURCE.read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "012b5fdaa1a918c8a88858ada5b8d1f2a09cd512cb3e27ef513aeb52cb063e69"
    )
    geometry = next(
        row
        for row in json.loads(raw, parse_float=F)["geometry"]
        if row["core"] == "BOKE" and row["taxon"] == "Betula"
    )
    assert geometry["anchor_order"] == ["BUS", "SOLSOE83"]
    first, second = geometry["anchor_xy_m"]
    weights = []
    for x, y in ((100000, 0), (0, 100000), (-100000, 0), (0, -100000)):
        da = (x - first[0]) ** 2 + (y - first[1]) ** 2
        db = (x - second[0]) ** 2 + (y - second[1]) ** 2
        weights.append(db / (da + db))
    capacity = (F(1),) * 4
    half = mask_extremes(capacity, tuple(weights), F(2))
    full = mask_extremes(capacity, tuple(weights), F(4))
    assert float(full.minimum) == pytest.approx(0.879422, abs=0.0000005)
    assert full.minimum == full.maximum == sum(weights) / 4
    assert float(half.minimum) == pytest.approx(0.808698, abs=0.0000005)
    assert float(half.maximum) == pytest.approx(0.950146, abs=0.0000005)
    masses = (F(1, 1000), *(F(i, 2) for i in range(1, 9)))
    envelope = [mask_extremes(capacity, tuple(weights), mass) for mass in masses]
    assert envelope[0].minimum == min(weights)
    assert envelope[0].maximum == max(weights)
    assert all(
        a.minimum <= b.minimum for a, b in zip(envelope, envelope[1:], strict=False)
    )
    assert all(
        a.maximum >= b.maximum for a, b in zip(envelope, envelope[1:], strict=False)
    )
    assert envelope[-1].minimum == envelope[-1].maximum == full.maximum
    with pytest.raises(ValueError, match="Retained mass"):
        mask_extremes(capacity, tuple(weights), F(0))


def test_partial_ties_and_shared_signed_contrast() -> None:
    capacities = (F(1), F(2), F(1))
    coefficients = (F(-2), F(1), F(1))
    result = mask_extremes(capacities, coefficients, F(3, 2))
    assert result.minimum == F(-1)
    assert result.maximum == 1
    assert sum(result.minimum_allocation) == sum(result.maximum_allocation) == F(3, 2)
    # The signed contrast is optimized once, not by subtracting unrelated masks.
    separate_a = mask_extremes((F(1), F(1)), (F(1), F(0)), F(1))
    separate_b = mask_extremes((F(1), F(1)), (F(1), F(0)), F(1))
    common = mask_extremes((F(1), F(1)), (F(0), F(0)), F(1))
    assert separate_a.maximum - separate_b.minimum == 1
    assert common.minimum == common.maximum == 0


def test_exhaustive_discrete_allocations_and_invalid_mass() -> None:
    caps = (F(1), F(1), F(1))
    values = (F(-2), F(1, 3), F(4))
    for retained in (F(1, 2), F(1), F(3, 2), F(2), F(5, 2), F(3)):
        extrema = mask_extremes(caps, values, retained)
        feasible = [
            sum(x * v for x, v in zip(row, values, strict=True)) / retained
            for row in product((F(0), F(1, 2), F(1)), repeat=3)
            if sum(row) == retained
        ]
        assert extrema.minimum == min(feasible) and extrema.maximum == max(feasible)
    with pytest.raises(ValueError, match="Retained mass"):
        mask_extremes(caps, values, F(4))
    with pytest.raises(ValueError, match="same nonempty axis"):
        mask_extremes(caps, values[:2], F(1))


def test_ordered_masses_bound_every_larger_feasible_mean() -> None:
    capacities = (F(1), F(1), F(1))
    values = (F(-3), F(1, 2), F(4))
    grid = (F(0), F(1, 2), F(1))
    rows = tuple(product(grid, repeat=3))
    for small in (F(1, 2), F(1), F(3, 2), F(2), F(5, 2), F(3)):
        extrema = mask_extremes(capacities, values, small)
        for row in rows:
            large = sum(row, F())
            if large < small:
                continue
            score = sum(x * value for x, value in zip(row, values, strict=True))
            assert extrema.minimum * large <= score <= extrema.maximum * large
