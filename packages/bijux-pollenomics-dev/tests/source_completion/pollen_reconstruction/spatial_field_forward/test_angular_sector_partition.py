"""A capacity-preserving equal-coefficient split preserves mask extremes."""

from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mask import (
    mask_extremes,
)


def test_partial_sector_split_preserves_both_extremes() -> None:
    retained = F(3, 2)
    parent = mask_extremes((F(2), F(1)), (F(3), F(1)), retained)
    children = mask_extremes((F(1, 2), F(3, 2), F(1)), (F(3), F(3), F(1)), retained)
    assert (parent.minimum, parent.maximum) == (children.minimum, children.maximum)
    for coarse, refined in (
        (parent.minimum_allocation, children.minimum_allocation),
        (parent.maximum_allocation, children.maximum_allocation),
    ):
        assert coarse == (refined[0] + refined[1], refined[2])


def test_zero_capacity_and_repeated_coefficients_preserve_extremes() -> None:
    parent = mask_extremes((F(2), F(1), F(0)), (F(-2), F(-2), F(4)), F(1))
    children = mask_extremes(
        (F(0), F(1), F(1), F(1), F(0)), (F(-2), F(-2), F(-2), F(-2), F(4)), F(1)
    )
    assert (parent.minimum, parent.maximum) == (children.minimum, children.maximum)


def test_duplicate_capacity_expands_the_feasible_mass_domain() -> None:
    with pytest.raises(ValueError, match="within total sector capacity"):
        mask_extremes((F(2), F(1)), (F(3), F(1)), F(4))
    result = mask_extremes((F(2), F(2), F(1)), (F(3), F(3), F(1)), F(4))
    assert sum(result.maximum_allocation, F()) == 4


def test_retained_boke_geometry_survives_sector_split() -> None:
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
    parent = mask_extremes((F(1),) * 4, tuple(weights), F(2))
    children = mask_extremes(
        (F(1, 3), F(2, 3), F(1), F(1), F(1)),
        (weights[0], weights[0], *weights[1:]),
        F(2),
    )
    assert (parent.minimum, parent.maximum) == (children.minimum, children.maximum)
