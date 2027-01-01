"""Independent exact controls for rounded-count evidence."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inputs.rounded_counts import (
    CountWitness,
    enumerate_count_witnesses,
    verify_scalable_witness,
)


def test_same_percentages_have_distinct_counts_and_unbounded_scaled_totals() -> None:
    reported = (F(50), F(50))
    witnesses = enumerate_count_witnesses(
        reported, decimals=0, minimum_total=1, maximum_total=5
    )
    assert witnesses == (CountWitness(2, (1, 1)), CountWitness(4, (2, 2)))
    assert verify_scalable_witness(reported, decimals=0, counts=(1, 1)) == witnesses[0]
    assert (
        verify_scalable_witness(reported, decimals=0, counts=(1000, 1000)).total == 2000
    )
    # If independent binomial sampling is separately assumed, the same 1/2
    # proportion has variance 1/8 at n=2 and 1/16 at n=4.
    assert F(1, 2) * F(1, 2) / 2 != F(1, 2) * F(1, 2) / 4
    with pytest.raises(ValueError, match="finite ordered total"):
        enumerate_count_witnesses(
            reported, decimals=0, minimum_total=1, maximum_total=None
        )


def test_half_up_boundary_rounding_and_rounded_zero() -> None:
    assert enumerate_count_witnesses(
        (F(13), F(88)), decimals=0, minimum_total=8, maximum_total=8
    ) == (CountWitness(8, (1, 7)),)
    assert not enumerate_count_witnesses(
        (F(12), F(88)), decimals=0, minimum_total=8, maximum_total=8
    )
    assert CountWitness(201, (1, 200)) in enumerate_count_witnesses(
        (F(0), F(100)), decimals=0, minimum_total=201, maximum_total=201
    )


def test_impossible_reports_known_total_and_invalid_inputs() -> None:
    assert not enumerate_count_witnesses(
        (F(80), F(80)), decimals=0, minimum_total=2, maximum_total=10
    )
    assert enumerate_count_witnesses(
        (F(50), F(50)), decimals=0, minimum_total=2, maximum_total=2
    ) == (CountWitness(2, (1, 1)),)
    with pytest.raises(ValueError, match="rounding grid"):
        enumerate_count_witnesses(
            (F(1, 3),), decimals=0, minimum_total=1, maximum_total=2
        )
    with pytest.raises(ValueError, match="nonnegative integers"):
        verify_scalable_witness((F(50), F(50)), decimals=0, counts=(True, 1))
    with pytest.raises(ValueError, match="do not witness"):
        verify_scalable_witness((F(50), F(50)), decimals=0, counts=(1, 2))
    with pytest.raises(ValueError, match="finite ordered total"):
        enumerate_count_witnesses(
            (F(50), F(50)), decimals=0, minimum_total=2, maximum_total=1
        )


def test_exhaustive_finite_certificate_matches_independent_rounding() -> None:
    from itertools import product
    import math

    reported = (F(33), F(33), F(33))
    independently_enumerated = set()
    for total in range(1, 13):
        for first, second, third in product(range(total + 1), repeat=3):
            counts = (first, second, third)
            if sum(counts) != total:
                continue
            rounded = tuple(
                F(math.floor(F(100 * count, total) + F(1, 2))) for count in counts
            )
            if rounded == reported:
                independently_enumerated.add(CountWitness(total, counts))
    actual = enumerate_count_witnesses(
        reported, decimals=0, minimum_total=1, maximum_total=12
    )
    assert set(actual) == independently_enumerated
    assert CountWitness(3, (1, 1, 1)) in actual


def test_unbounded_simplex_has_a_scalable_witness_or_exact_refusal() -> None:
    from bijux_pollenomics.analysis.lra.inputs.rounded_counts import (
        construct_unbounded_witness,
    )

    for reported in ((F(50), F(50)), (F(33), F(33), F(33)), (F(0), F(100)), (F(100),)):
        witness = construct_unbounded_witness(reported, decimals=0)
        assert witness is not None
        assert (
            verify_scalable_witness(reported, decimals=0, counts=witness.counts)
            == witness
        )
        scaled = tuple(17 * count for count in witness.counts)
        assert (
            verify_scalable_witness(reported, decimals=0, counts=scaled).total
            == 17 * witness.total
        )
    assert construct_unbounded_witness((F(80), F(80)), decimals=0) is None
    assert construct_unbounded_witness((F(49), F(50)), decimals=0) is None
    # Upper endpoints are excluded: 49.5 + 49.5 + 0.5 = 99.5, so this
    # deliberately impossible axis cannot reach 100 under the stated bins.
    assert construct_unbounded_witness((F(49), F(49), F(0)), decimals=0) is None
