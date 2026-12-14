"""Common-mask joint response controls and a separating contrast."""

from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mask import (
    mask_extremes,
)


def test_marginally_admissible_target_is_not_jointly_attainable() -> None:
    capacity = (F(1), F(1))
    axes = ((F(1), F(0)), (F(0), F(1)))
    target = (F(4, 5), F(4, 5))
    marginals = tuple(mask_extremes(capacity, values, F(1)) for values in axes)
    assert all(
        m.minimum <= value <= m.maximum
        for m, value in zip(marginals, target, strict=True)
    )
    combined = tuple(x + y for x, y in zip(*axes, strict=True))
    assert mask_extremes(capacity, combined, F(1)).maximum == 1 < sum(target)
    allocation = (F(3, 5), F(2, 5))
    assert sum(allocation) == 1
    assert (
        tuple(
            sum((x * c for x, c in zip(allocation, axis, strict=True)), F())
            for axis in axes
        )
        == allocation
    )


def test_retained_boke_geometry_has_incompatible_separate_extrema() -> None:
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
    b = tuple(1 - x for x in a)
    caps = (F(1),) * 4
    a_max = mask_extremes(caps, a, F(1)).maximum
    b_max = mask_extremes(caps, b, F(1)).maximum
    assert a_max + b_max > 1
    combined = tuple(x + y for x, y in zip(a, b, strict=True))
    assert mask_extremes(caps, combined, F(1)).maximum == 1
