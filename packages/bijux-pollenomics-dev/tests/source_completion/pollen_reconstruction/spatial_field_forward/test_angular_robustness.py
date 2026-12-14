"""Exact coefficient-perturbation controls for finite shared masks."""

from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mask import (
    mask_extremes,
)


def score(allocation: tuple[F, ...], values: tuple[F, ...], mass: F) -> F:
    return (
        sum((x * value for x, value in zip(allocation, values, strict=True)), F())
        / mass
    )


def verify(
    capacities: tuple[F, ...], values: tuple[F, ...], errors: tuple[F, ...], mass: F
) -> None:
    changed = tuple(x + error for x, error in zip(values, errors, strict=True))
    epsilon = max(map(abs, errors))
    before = mask_extremes(capacities, values, mass)
    after = mask_extremes(capacities, changed, mass)
    assert abs(before.maximum - after.maximum) <= epsilon
    assert abs(before.minimum - after.minimum) <= epsilon
    assert (
        after.maximum - score(before.maximum_allocation, changed, mass) <= 2 * epsilon
    )
    assert (
        score(before.minimum_allocation, changed, mass) - after.minimum <= 2 * epsilon
    )


def test_signed_coefficient_swaps_and_partial_allocations() -> None:
    caps = (F(1), F(2), F(1))
    values = (F(-1), F(0), F(1))
    for errors in product((F(-1, 4), F(0), F(1, 4)), repeat=3):
        for mass in (F(1, 2), F(3, 2), F(4)):
            verify(caps, values, errors, mass)
    original = mask_extremes((F(1), F(1)), (F(1), F(9, 10)), F(1))
    changed = mask_extremes((F(1), F(1)), (F(9, 10), F(1)), F(1))
    assert original.maximum == changed.maximum == 1
    assert changed.maximum - score(
        original.maximum_allocation, (F(9, 10), F(1)), F(1)
    ) == F(1, 10)


def test_retained_boke_bearings_with_explicit_synthetic_error() -> None:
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
    verify((F(1),) * 4, tuple(weights), (F(1, 100), F(-1, 100), F(), F()), F(2))


def test_regret_bound_is_sharp_and_strict_gap_matters() -> None:
    caps = (F(1), F(1))
    original = mask_extremes(caps, (F(0), F(0)), F(1))
    changed = (F(-1, 10), F(1, 10))
    perturbed = mask_extremes(caps, changed, F(1))
    assert perturbed.maximum - score(original.maximum_allocation, changed, F(1)) == F(
        1, 5
    )
    epsilon = F(1, 10)
    assert F(1) - epsilon == F(4, 5) + epsilon
    assert F(1) - epsilon > F(79, 100) + epsilon
