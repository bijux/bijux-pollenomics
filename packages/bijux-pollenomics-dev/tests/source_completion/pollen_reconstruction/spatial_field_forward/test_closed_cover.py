"""Captured coefficient and exact closed-cover controls."""

from fractions import Fraction as F
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.closed_cover import (
    Interval,
    equivalent_cover,
    first_share,
    retained_shares,
    strict_order,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
SOURCE = (
    ROOT
    / "reports/science/pollen-reconstruction/spatial-field-forward/continuous-receiver/receiver-angle-moments-result.json"
)
SHA = "79aabe3fb9f63d0bfeaf899fa65682be32ac31ab872a8989ec7f2eefaf657d4f"


def test_six_captured_shares_are_separated() -> None:
    boxes = retained_shares(SOURCE.read_bytes(), SHA)
    assert len(boxes) == 6
    for core in ("BOKE", "BUS", "SOLSOE83"):
        assert strict_order(boxes[(core, "Betula")], boxes[(core, "Ulmus")]) == -1
    assert boxes[("BOKE", "Betula")].lower > F("0.987091648")
    assert boxes[("BOKE", "Ulmus")].upper < F("0.988416550")
    assert boxes[("SOLSOE83", "Ulmus")].lower - boxes[("SOLSOE83", "Betula")].upper > F(
        "0.000000167"
    )
    with pytest.raises(ValueError, match="identity"):
        retained_shares(SOURCE.read_bytes() + b" ", SHA)


def test_complement_and_overlap_are_not_assumed() -> None:
    with pytest.raises(ValueError, match="cannot satisfy"):
        first_share(
            {
                "K": Interval(F(1), F(1)),
                "B1": Interval(F(1, 4), F(1, 3)),
                "B2": Interval(F(1, 4), F(1, 3)),
            }
        )
    assert strict_order(Interval(F(1, 4), F(1, 2)), Interval(F(1, 2), F(3, 4))) == 0


def test_equivalence_and_swapped_anchors() -> None:
    for h, g in ((F(2, 5), F(3, 4)), (F(2, 5), F(2, 5))):
        for x in (F(0), F(1, 4), F(1)):
            for y in (F(0), F(2, 3), F(1)):
                result, weight = equivalent_cover(x, y, h, g)
                assert result == y + weight * (x - y)
                assert min(h, g) <= weight <= max(h, g)
                assert equivalent_cover(y, x, 1 - h, 1 - g)[0] == result
                if h == g:
                    assert result == h * x + (1 - h) * y


def test_near_endpoint_weights_and_fixed_weight_worst_case() -> None:
    h, g = F(2, 5), F(3, 4)
    midpoint = (h + g) / 2
    for n in (100, 10_000, 1_000_000):
        near_h = equivalent_cover(F(1, n), F(0), h, g)[1]
        near_g = equivalent_cover(F(1), F(n - 1, n), h, g)[1]
        assert h < near_h < g and h < near_g < g
        assert near_h - h < F(1, n)
        assert g - near_g < F(1, n)
        assert abs(near_h - midpoint) <= (g - h) / 2
        assert abs(near_g - midpoint) <= (g - h) / 2
    with pytest.raises(ValueError, match="exact fractions"):
        equivalent_cover(0.5, F(0), h, g)  # type: ignore[arg-type]


def test_reconstructs_separate_taxon_responses() -> None:
    x, y, h, g = F(1, 4), F(3, 4), F(2, 5), F(3, 5)
    k_a, k_b, ppe_a, ppe_b = F(3, 7), F(5, 11), F(7, 3), F(11, 4)
    pollen_a = ppe_a * (k_a * h * x + k_a * (1 - h) * y)
    pollen_b = ppe_b * (k_b * g * (1 - x) + k_b * (1 - g) * (1 - y))
    recovered_a, recovered_b = pollen_a / (ppe_a * k_a), pollen_b / (ppe_b * k_b)
    assert equivalent_cover(x, y, h, g)[0] == recovered_a / (recovered_a + recovered_b)
