"""Exact controls for every optimal finite angular allocation."""

from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mask import (
    mask_extremes,
)


def test_tied_and_unique_optimal_faces_include_all_allocations() -> None:
    grid = (F(0), F(1, 2), F(1))
    for capacities in ((F(1), F(1), F(1)), (F(1), F(0), F(1))):
        for coefficients in ((F(2), F(2), F(0)), (F(2), F(1), F(-1))):
            for mass in (F(1, 2), F(1), F(2)):
                optimum = mask_extremes(capacities, coefficients, mass)
                threshold = min(
                    c
                    for c, x in zip(
                        coefficients, optimum.maximum_allocation, strict=True
                    )
                    if x > 0
                )
                for allocation in product(grid, repeat=3):
                    if sum(allocation) != mass or any(
                        x > cap for x, cap in zip(allocation, capacities, strict=True)
                    ):
                        continue
                    score = (
                        sum(
                            (
                                x * c
                                for x, c in zip(allocation, coefficients, strict=True)
                            ),
                            F(),
                        )
                        / mass
                    )
                    face = all(
                        (c <= threshold or x == cap) and (c >= threshold or x == 0)
                        for x, cap, c in zip(
                            allocation, capacities, coefficients, strict=True
                        )
                    )
                    assert (score == optimum.maximum) == face
    tied = mask_extremes((F(1),) * 3, (F(2), F(2), F(0)), F(1))
    assert tied.maximum == 2
    assert tied.maximum_allocation in ((F(1), F(0), F(0)), (F(0), F(1), F(0)))
    assert (
        sum(
            (
                x * c
                for x, c in zip(
                    (F(1, 2), F(1, 2), F(0)), (F(2), F(2), F(0)), strict=True
                )
            ),
            F(),
        )
        == 2
    )


def test_boke_four_bearing_binary_optimum_has_strict_cutoff() -> None:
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
    ordered = sorted(weights)
    assert ordered[-3] < ordered[-2]
    optimum = mask_extremes((F(1),) * 4, tuple(weights), F(2))
    allocations = [row for row in product((F(0), F(1)), repeat=4) if sum(row) == 2]
    winners = [
        row
        for row in allocations
        if sum((x * c for x, c in zip(row, weights, strict=True)), F()) / 2
        == optimum.maximum
    ]
    assert winners == [optimum.maximum_allocation]
