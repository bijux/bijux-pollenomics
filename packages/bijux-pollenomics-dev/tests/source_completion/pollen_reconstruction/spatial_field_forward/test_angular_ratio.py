"""Exact shared-mask controls for normalized response certificates."""

from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mask import (
    mask_extremes,
)


def test_numerator_maximum_need_not_maximize_ratio() -> None:
    capacity = (F(1),) * 3
    a, b = (F(9), F(4), F(1)), (F(9), F(1), F(9))
    numerator = mask_extremes(capacity, a, F(1))
    assert numerator.maximum_allocation == (F(1), F(0), F(0))
    assert a[0] / (a[0] + b[0]) == F(1, 2)
    upper_residual = tuple(5 * x - 4 * (x + y) for x, y in zip(a, b, strict=True))
    upper = mask_extremes(capacity, upper_residual, F(1))
    assert upper.maximum == 0 and upper.maximum_allocation == (F(0), F(1), F(0))
    assert a[1] / (a[1] + b[1]) == F(4, 5)
    lower_residual = tuple(10 * x - (x + y) for x, y in zip(a, b, strict=True))
    lower = mask_extremes(capacity, lower_residual, F(1))
    assert lower.minimum == 0 and lower.minimum_allocation == (F(0), F(0), F(1))
    assert a[2] / (a[2] + b[2]) == F(1, 10)


def test_zero_denominator_does_not_define_a_ratio() -> None:
    residual = mask_extremes((F(1),), (F(0),), F(1))
    assert residual.minimum == residual.maximum == 0
    with pytest.raises(ZeroDivisionError):
        _ = F(0) / (F(0) + F(0))


def test_boke_geometry_with_synthetic_positive_second_response() -> None:
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    raw = (
        root / "reports/science/pollen-reconstruction/spatial-field-forward/result.json"
    ).read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "012b5fdaa1a918c8a88858ada5b8d1f2a09cd512cb3e27ef513aeb52cb063e69"
    )
    geometry = next(
        row
        for row in json.loads(raw, parse_float=F)["geometry"]
        if row["core"] == "BOKE" and row["taxon"] == "Betula"
    )
    first, second = geometry["anchor_xy_m"]
    weights = []
    for x, y in ((100000, 0), (0, 100000), (-100000, 0), (0, -100000)):
        da = (x - first[0]) ** 2 + (y - first[1]) ** 2
        db = (x - second[0]) ** 2 + (y - second[1]) ** 2
        weights.append(db / (da + db))
    a = tuple(weights)
    b = tuple(F(1, 5) + x * x for x in a)
    ratios = tuple(x / (x + y) for x, y in zip(a, b, strict=True))
    limit = max(ratios)
    residual = tuple(x - limit * (x + y) for x, y in zip(a, b, strict=True))
    optimum = mask_extremes((F(1),) * 4, residual, F(1))
    assert optimum.maximum == 0
    assert all(x + y > 0 for x, y in zip(a, b, strict=True))
