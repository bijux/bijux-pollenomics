from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.fusion.robust_variance import (
    minimax_weight,
    worst_two_source_variance,
)


def test_positive_dependence_changes_optimal_source_weight() -> None:
    independent_weight, independent_variance = minimax_weight(F(1), F(2), F(0))
    assert (independent_weight, independent_variance) == (F(4, 5), F(4, 5))
    actual = worst_two_source_variance(F(4, 5), F(1), F(2), F(-1), F(1, 2))
    assert actual == F(28, 25) > independent_variance
    assert minimax_weight(F(1), F(2), F(1, 2)) == (F(1), F(1))
    for w in (F(0), F(1, 4), F(4, 5), F(1)):
        # f(w)=3(w-1)^2+1 proves the global minimum for the whole interval.
        assert (
            worst_two_source_variance(w, F(1), F(2), F(-1), F(1, 2))
            == 3 * (w - 1) ** 2 + 1
        )


def test_equal_and_degenerate_sources() -> None:
    assert minimax_weight(F(1), F(1), F(1, 2)) == (F(1, 2), F(3, 4))
    assert minimax_weight(F(1), F(1), F(1)) == (F(1), F(1))
    assert minimax_weight(F(0), F(2), F(1)) == (F(1), F(0))
    assert minimax_weight(F(0), F(0), F(0)) == (F(1), F(0))
    assert worst_two_source_variance(F(1, 2), F(1), F(1), F(-1), F(-1)) == 0
    for lower, upper in ((F(-2), F(0)), (F(1), F(0)), (F(0), F(2))):
        with pytest.raises(ValueError):
            worst_two_source_variance(F(1, 2), F(1), F(1), lower, upper)
    with pytest.raises(ValueError):
        minimax_weight(F(-1), F(1), F(0))


def test_compact_psd_family_and_unbiased_geographic_weights() -> None:
    from bijux_pollenomics.analysis.uncertainty.fusion.robust_variance import (
        three_source_worst,
    )

    assert three_source_worst((F(1), F(0), F(0))) == 1
    assert three_source_worst((F(0), F(1), F(0))) == 4
    assert three_source_worst((F(0), F(0), F(1))) == 9
    assert three_source_worst((F(1, 3), F(1, 3), F(1, 3))) == 4
    with pytest.raises(ValueError):
        three_source_worst((F(0), F(0), F(0)))
    with pytest.raises(ValueError):
        three_source_worst((F(2), F(-1), F(0)))


def test_shared_error_cancels_from_the_declared_depth_contrast() -> None:
    from bijux_pollenomics.analysis.uncertainty.fusion.robust_variance import (
        depth_difference_variance,
    )

    assert depth_difference_variance(F(3), F(1)) == 2
    assert depth_difference_variance(F(0), F(1)) == 2
    # Chebyshev's inequality gives P(|error| >= 7) <= 2/49 < 1/20.
    assert F(2, 49) < F(1, 20)
    with pytest.raises(ValueError):
        depth_difference_variance(F(-1), F(1))
