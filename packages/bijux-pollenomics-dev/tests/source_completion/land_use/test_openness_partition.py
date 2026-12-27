"""Exact witnesses preserve common-denominator and nesting assumptions."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.source_completion.land_use.openness_partition import (
    allocate,
    non_cereal_remainder,
    union_bounds,
    union_witness,
    used_fraction_bounds,
)


def test_exact_witnesses_cover_all_feasible_used_fractions() -> None:
    for openness in (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)):
        for cereal in (F(0), openness):
            assert used_fraction_bounds(openness, cereal) == (cereal, F(1))
            for used in (cereal, (1 + cereal) / 2, F(1)):
                witness = allocate(openness, used, cereal)
                assert witness.open_in_used + witness.open_in_unused == openness
                assert cereal <= witness.open_in_used <= used
                assert witness.open_in_unused <= 1 - used
                if used:
                    assert witness.used_openness == witness.open_in_used / used
                else:
                    assert witness.used_openness is None
                if used < 1:
                    assert witness.unused_openness == witness.open_in_unused / (
                        1 - used
                    )
                else:
                    assert witness.unused_openness is None


def test_nested_area_and_zero_cereal_do_not_identify_use() -> None:
    assert union_bounds(F(3, 5), F(1, 2)) == (F(3, 5), F(1))
    assert union_witness(F(3, 5), F(1, 2), F(1, 2)) == F(3, 5)
    assert union_witness(F(3, 5), F(1, 2), F(1, 10)) == F(1)
    assert union_witness(F(2, 5), F(1, 2), F(0)) == F(9, 10)
    with pytest.raises(ValueError, match="common area"):
        union_witness(F(3, 5), F(1, 2), F(0))
    assert non_cereal_remainder(F(3, 5), F(1, 10)) == F(1, 2)
    assert used_fraction_bounds(F(3, 5), F(0)) == (F(0), F(1))
    non_cereal = allocate(F(3, 5), F(3, 10), F(0))
    assert non_cereal.used == F(3, 10)
    with pytest.raises(ValueError, match="exceeds"):
        used_fraction_bounds(F(1, 4), F(1, 2))
    with pytest.raises(ValueError, match="cannot contain"):
        allocate(F(1, 2), F(1, 8), F(1, 4))
    with pytest.raises(ValueError, match="exact fraction"):
        allocate(F(1, 2), True, F(0))  # type: ignore[arg-type]


def test_equal_openness_and_canopy_retention_controls() -> None:
    observed = F(3, 5)
    for used in (F(1, 4), F(1, 2), F(3, 4)):
        equal = allocate(observed, used, F(0), open_used=used * observed)
        assert equal.used_openness == equal.unused_openness == observed
    wooded = allocate(observed, F(1, 2), F(0), open_used=F(1, 10))
    cleared = allocate(observed, F(1, 2), F(0), open_used=F(1, 2))
    assert wooded.used_openness == F(1, 5)
    assert cleared.used_openness == 1
    assert wooded.open_in_used + wooded.open_in_unused == observed
    assert cleared.open_in_used + cleared.open_in_unused == observed
    with pytest.raises(ValueError, match="common support"):
        allocate(observed, F(1, 2), F(0), open_used=F(0))


def test_only_matching_quantities_can_be_subtracted() -> None:
    from bijux_pollenomics_dev.source_completion.land_use.openness_partition import (
        Measure,
        difference,
        sum_disjoint_open_areas,
    )

    observed = Measure(F(1, 2), "pollen_fraction", "fraction", "grid", "window", True)
    same = Measure(F(1, 4), "pollen_fraction", "fraction", "grid", "window", True)
    cropland = Measure(F(1, 4), "cropland_fraction", "fraction", "grid", "window", True)
    unknown = Measure(F(1, 4), "pollen_fraction", "fraction", "grid", "window", False)
    assert difference(observed, same) == F(1, 4)
    with pytest.raises(ValueError, match="Quantities"):
        difference(observed, cropland)
    with pytest.raises(ValueError, match="support"):
        difference(observed, unknown)
    modeled_open = Measure(
        F(3, 5), "modeled_open_cover", "fraction", "grid", "window", True
    )
    modeled_cereal = Measure(
        F(1, 10), "modeled_cereal_cover", "fraction", "grid", "window", True
    )
    kk10 = Measure(F(1, 4), "modeled_land_use", "fraction", "grid", "window", True)
    with pytest.raises(ValueError, match="Quantities"):
        difference(modeled_open, kk10)
    with pytest.raises(ValueError, match="disjoint"):
        sum_disjoint_open_areas(modeled_open, modeled_cereal)
    open_used = Measure(F(1, 5), "open_in_used", "fraction", "grid", "window", True)
    open_unused = Measure(F(2, 5), "open_in_unused", "fraction", "grid", "window", True)
    assert sum_disjoint_open_areas(open_used, open_unused) == F(3, 5)


def test_two_partition_prediction_and_unidentified_equal_openness() -> None:
    from bijux_pollenomics_dev.source_completion.land_use.openness_partition import (
        openness_prediction,
    )

    assert openness_prediction(F(0), F(1, 5), F(4, 5)) == F(4, 5)
    assert openness_prediction(F(1), F(1, 5), F(4, 5)) == F(1, 5)
    for used in (F(0), F(1, 3), F(1)):
        assert openness_prediction(used, F(2, 3), F(2, 3)) == F(2, 3)
    with pytest.raises(ValueError, match="used fraction"):
        openness_prediction(F(6, 5), F(1, 2), F(1, 2))


def test_same_grazing_exposure_different_tree_retention_changes_openness() -> None:
    from bijux_pollenomics_dev.source_completion.land_use.openness_partition import (
        openness_prediction,
    )

    # Synthetic classes partition managed land into retained canopy and open land.
    used, unused_open = F(1, 2), F(1, 5)
    retained_canopy = (F(4, 5), F(1, 5))
    predictions = tuple(
        openness_prediction(used, 1 - canopy, unused_open) for canopy in retained_canopy
    )
    assert predictions == (F(1, 5), F(1, 2))


def test_cereal_share_zero_preserves_non_cereal_crop_possibility() -> None:
    from bijux_pollenomics_dev.source_completion.land_use.openness_partition import (
        crop_fraction_bounds,
    )

    assert crop_fraction_bounds(F(0), F(0), F(1, 2)) == (F(0), F(1))
    assert crop_fraction_bounds(F(1, 10), F(0), F(1, 2)) == (F(1, 5), F(1))
    assert crop_fraction_bounds(F(1, 10), F(1, 4), F(1, 2)) == (F(1, 5), F(2, 5))
    with pytest.raises(ValueError, match="incompatible"):
        crop_fraction_bounds(F(1, 10), F(0), F(0))
    with pytest.raises(ValueError, match="reversed"):
        crop_fraction_bounds(F(0), F(1, 2), F(1, 4))
    with pytest.raises(ValueError, match="feasible"):
        crop_fraction_bounds(F(3, 4), F(1, 2), F(1, 2))
