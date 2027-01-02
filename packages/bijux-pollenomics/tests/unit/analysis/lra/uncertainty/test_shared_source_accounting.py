"""Check shared latent source identities and finite variance decomposition."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.lra.uncertainty.shared_source_accounting import (
    SourceUse,
    validate_shared_sources,
)


def test_shared_source_is_not_double_attributed_or_redrawn() -> None:
    regional = SourceUse("calibration", "regional", "draw-a", True)
    local = SourceUse("calibration", "local", "draw-a", False)
    validate_shared_sources((regional, local))
    with pytest.raises(ValueError, match="more than once"):
        validate_shared_sources(
            (regional, SourceUse("calibration", "local", "draw-a", True))
        )
    with pytest.raises(ValueError, match="inconsistent"):
        validate_shared_sources(
            (regional, SourceUse("calibration", "local", "draw-b", False))
        )
    with pytest.raises(ValueError, match="duplicated"):
        validate_shared_sources((regional, regional))
    validate_shared_sources((regional, SourceUse("other", "local", "draw-a", True)))


def test_total_variance_retains_the_shared_joint_law() -> None:
    outcomes = [2 * theta + error for theta, error in product((-1, 1), repeat=2)]
    independent = [
        first + second + error for first, second, error in product((-1, 1), repeat=3)
    ]
    assert sum((F(x * x) for x in outcomes), F()) / len(outcomes) == 5
    assert sum((F(x * x) for x in independent), F()) / len(independent) == 3
    assert F(1) + F(4) == 5
