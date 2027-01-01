from fractions import Fraction

import pytest

from bijux_pollenomics.analysis.chronology.window_support.mass import allocate_mass


def test_conserves_admitted_mass_with_joint_realization() -> None:
    result = allocate_mass(
        sample="core:sample",
        taxon="cereal",
        realization="core:draw-1",
        count=10,
        window_ids=("early", "late"),
        weights=(("early", Fraction(2, 5)), ("late", Fraction(3, 5))),
    )
    assert (result.sample, result.taxon, result.realization) == (
        "core:sample",
        "cereal",
        "core:draw-1",
    )
    assert tuple(item.mass for item in result.allocations) == (4, 6)
    assert sum(item.mass for item in result.allocations) == 10


def test_gap_and_outside_mass_remain_explicit() -> None:
    result = allocate_mass(
        sample="s",
        taxon="t",
        realization="r",
        count=10,
        window_ids=("window",),
        weights=(
            ("window", Fraction(1, 5)),
            ("outside", Fraction(2, 5)),
            ("unresolved", Fraction(2, 5)),
        ),
    )
    assert [(x.bucket, x.mass) for x in result.allocations] == [
        ("window", 2),
        ("outside", 4),
        ("unresolved", 4),
    ]


@pytest.mark.parametrize(
    "weights",
    [
        (("a", Fraction(1)), ("b", Fraction(1))),
        (("a", Fraction(-1)), ("b", Fraction(2))),
        (("a", Fraction(1, 2)), ("a", Fraction(1, 2))),
        (("unknown", Fraction(1)),),
        (("a", Fraction(1, 2)),),
    ],
)
def test_invalid_or_unconserved_allocations_are_refused(weights: tuple) -> None:
    with pytest.raises(ValueError):
        allocate_mass(
            sample="s",
            taxon="t",
            realization="r",
            count=10,
            window_ids=("a", "b"),
            weights=weights,
        )


def test_iterator_weights_are_refused() -> None:
    with pytest.raises(ValueError):
        allocate_mass(
            sample="s",
            taxon="t",
            realization="r",
            count=1,
            window_ids=("w",),
            weights=iter((("w", Fraction(1)),)),
        )
