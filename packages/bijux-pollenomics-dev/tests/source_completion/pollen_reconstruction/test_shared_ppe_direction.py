"""Exercise exact finite-panel direction against the REVEALS consumer."""

from fractions import Fraction
from typing import cast

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_ppe_direction import (
    DirectionWitness,
    classify_shared_ppe_direction,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

AXIS = ("focal", "other-a", "other-b")
FACTORS = tuple(map(Fraction, (1, 1, 1)))


def _f(values: tuple[int, ...]) -> tuple[Fraction, ...]:
    return tuple(map(Fraction, values))


def _classify(first: tuple[int, ...], second: tuple[int, ...]) -> DirectionWitness:
    return classify_shared_ppe_direction(
        AXIS, _f(first), _f(second), FACTORS, focal="focal", second_taxa=AXIS
    )


@pytest.mark.parametrize(
    "first,second,classification",
    [
        ((1, 2, 2), (2, 1, 1), "strictly-increasing"),
        ((2, 1, 1), (1, 2, 2), "strictly-decreasing"),
        ((1, 2, 2), (2, 4, 4), "equal"),
        ((0, 1, 1), (1, 0, 0), "strictly-increasing"),
        ((1, 3, 1), (1, 1, 3), "parameter-dependent"),
    ],
)
def test_exact_witnesses_reach_real_reveals(
    first: tuple[int, ...], second: tuple[int, ...], classification: str
) -> None:
    witness = _classify(first, second)
    assert witness.classification == classification
    for ppe, sign in ((witness.increasing_ppe, 1), (witness.decreasing_ppe, -1)):
        if ppe is None:
            continue
        assert all(value > 0 for value in ppe)
        exact_sum = sum(
            (
                term / value
                for term, value in zip(witness.cross_products, ppe, strict=True)
            ),
            Fraction(),
        )
        assert sign * exact_sum > 0
        left = reveals_cover(
            first, list(map(float, ppe)), (1, 1, 1), round_digits=None
        )[0]
        right = reveals_cover(
            second, list(map(float, ppe)), (1, 1, 1), round_digits=None
        )[0]
        assert sign * (right - left) > 0
    if classification == "equal":
        assert all(term == 0 for term in witness.cross_products)
        for equal_ppe in ((1, 1, 1), (1, 2, 5)):
            assert reveals_cover(first, equal_ppe, (1, 1, 1), round_digits=None)[
                0
            ] == pytest.approx(
                reveals_cover(second, equal_ppe, (1, 1, 1), round_digits=None)[0]
            )


def test_mixed_sign_witnesses_can_reverse_under_shared_parameters() -> None:
    witness = _classify((1, 3, 1), (1, 1, 3))
    assert witness.cross_products == _f((0, 2, -2))
    assert witness.increasing_ppe is not None and witness.decreasing_ppe is not None
    assert witness.increasing_ppe != witness.decreasing_ppe


def test_nonuniform_fixed_deposition_is_used_in_cross_products() -> None:
    first, second = _f((2, 3, 1)), _f((3, 1, 4))
    factors = _f((2, 3, 4))
    witness = classify_shared_ppe_direction(
        AXIS, first, second, factors, focal="focal", second_taxa=AXIS
    )
    assert witness.cross_products == (Fraction(), Fraction(7, 6), Fraction(-5, 8))
    for ppe, sign in ((witness.increasing_ppe, 1), (witness.decreasing_ppe, -1)):
        assert ppe is not None
        before = reveals_cover(first, ppe, factors, round_digits=None)[0]
        after = reveals_cover(second, ppe, factors, round_digits=None)[0]
        assert sign * (after - before) > 0


def test_refuses_unqualified_axes_zero_support_and_nonpositive_factors() -> None:
    with pytest.raises(ValueError, match="ordered taxon axis"):
        classify_shared_ppe_direction(
            ("a", "a"),
            _f((1, 1)),
            _f((1, 1)),
            _f((1, 1)),
            focal="a",
            second_taxa=("a", "a"),
        )
    with pytest.raises(ValueError, match="ordered taxon axis"):
        classify_shared_ppe_direction(
            AXIS, _f((1, 2)), _f((1, 2, 3)), FACTORS, focal="focal", second_taxa=AXIS
        )
    with pytest.raises(ValueError, match="exact Fractions"):
        classify_shared_ppe_direction(
            AXIS,
            cast(tuple[Fraction, ...], (1, 2, 3)),
            _f((1, 2, 3)),
            FACTORS,
            focal="focal",
            second_taxa=AXIS,
        )
    with pytest.raises(ValueError, match="ordered taxon axis"):
        classify_shared_ppe_direction(
            AXIS,
            _f((1, 2, 3)),
            _f((1, 2, 3)),
            FACTORS,
            focal="focal",
            second_taxa=AXIS[::-1],
        )
    with pytest.raises(ValueError, match="totals"):
        _classify((0, 0, 0), (1, 2, 3))
    with pytest.raises(ValueError, match="factors"):
        classify_shared_ppe_direction(
            AXIS,
            _f((1, 2, 3)),
            _f((1, 2, 3)),
            _f((1, 0, 1)),
            focal="focal",
            second_taxa=AXIS,
        )


def test_one_taxon_and_absent_focal_have_equal_shares() -> None:
    single = classify_shared_ppe_direction(
        ("a",), _f((1,)), _f((4,)), _f((2,)), focal="a", second_taxa=("a",)
    )
    absent = _classify((0, 2, 1), (0, 1, 3))
    assert single.classification == absent.classification == "equal"
    assert single.increasing_ppe is single.decreasing_ppe is None
    assert absent.increasing_ppe is absent.decreasing_ppe is None
