"""Exact controls for coarsening unequal angular coefficients."""

import json
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mask import (
    mask_extremes,
)


def test_averaging_unequal_coefficients_erases_admissible_extremes() -> None:
    fine = mask_extremes((F(1), F(1)), (F(0), F(1)), F(1))
    averaged = mask_extremes((F(2),), (F(1, 2),), F(1))
    assert (fine.minimum, fine.maximum) == (F(0), F(1))
    assert (averaged.minimum, averaged.maximum) == (F(1, 2), F(1, 2))
    proportional = (F(1, 2), F(1, 2))
    assert sum(
        (x * c for x, c in zip(proportional, (F(0), F(1)), strict=True)), F()
    ) == F(1, 2)


def test_interval_encloses_every_small_shared_mass_selection() -> None:
    lower, upper = F(-2), F(3)
    for coefficients in product((F(-2), F(0), F(3)), repeat=3):
        for allocation in product((F(0), F(1, 2), F(1)), repeat=3):
            mass = sum(allocation, F())
            score = sum(
                (x * c for x, c in zip(allocation, coefficients, strict=True)), F()
            )
            assert mass * lower <= score <= mass * upper


def test_retained_boke_bearings_have_a_strict_coarsening_gap() -> None:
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
    for x, y in ((100000, 0), (0, 100000)):
        da = (x - first[0]) ** 2 + (y - first[1]) ** 2
        db = (x - second[0]) ** 2 + (y - second[1]) ** 2
        weights.append(db / (da + db))
    fine = mask_extremes((F(1), F(1)), tuple(weights), F(1))
    coarse = mask_extremes((F(2),), (sum(weights, F()) / 2,), F(1))
    assert fine.minimum < coarse.minimum == coarse.maximum < fine.maximum
