"""Detect lost REVEALS direction for actual represented two-taxon inputs."""

from __future__ import annotations

from fractions import Fraction
import math

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.reveals_direction import (
    compare_reveals_direction,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

YOUNGER = (506, 36)
OLDER = (408, 68)
KERNEL = (1.0, 1.0)


def exact_difference(ratio: float) -> Fraction:
    r = Fraction.from_float(ratio)
    return Fraction(506, 1) / (506 + 36 * r) - Fraction(408, 1) / (408 + 68 * r)


def test_represented_consumer_direction_and_genuine_tie() -> None:
    assert (
        compare_reveals_direction(
            YOUNGER, OLDER, (1.0, 1.0), (1.0, 1.0), KERNEL, KERNEL
        )
        == 1
    )
    assert (
        compare_reveals_direction(
            OLDER, YOUNGER, (1.0, 1.0), (1.0, 1.0), KERNEL, KERNEL
        )
        == -1
    )
    assert (
        compare_reveals_direction(
            YOUNGER, (1012, 72), (1.0, 1.0), (1.0, 1.0), KERNEL, KERNEL
        )
        == 0
    )


def _assert_guard_refuses_rounding_tie(ratio: float, digits: int | None) -> None:
    ppe = (ratio, 1.0)
    assert exact_difference(ratio) > 0
    first = reveals_cover(YOUNGER, ppe, KERNEL, round_digits=digits)[0]
    second = reveals_cover(OLDER, ppe, KERNEL, round_digits=digits)[0]
    assert first == second
    with pytest.raises(ValidationError, match="does not retain") as raised:
        compare_reveals_direction(
            YOUNGER, OLDER, ppe, ppe, KERNEL, KERNEL, round_digits=digits
        )
    assert raised.value.reason_code == "unresolved_reveals_direction"


def test_guard_refuses_unrounded_extreme_ratio_tie() -> None:
    """Require the real binary64 loss control as a gate observation."""
    _assert_guard_refuses_rounding_tie(1e-300, None)


@pytest.mark.parametrize("ratio,digits", [(1e-300, 3), (1e300, 3)])
def test_pointwise_guard_refuses_actual_rounding_tie_with_exact_strict_direction(
    ratio: float, digits: int | None
) -> None:
    _assert_guard_refuses_rounding_tie(ratio, digits)


def test_unrounded_large_ratio_can_preserve_direction() -> None:
    ppe = (1e300, 1.0)
    assert exact_difference(ppe[0]) > 0
    assert compare_reveals_direction(YOUNGER, OLDER, ppe, ppe, KERNEL, KERNEL) == 1


def test_independent_positive_responses_can_reverse_direction() -> None:
    younger, older = (160, 65), (225, 87)
    assert (
        compare_reveals_direction(
            younger, older, (0.9, 1.0), (1.1, 1.0), KERNEL, KERNEL
        )
        == 1
    )
    assert (
        compare_reveals_direction(
            younger, older, (1.1, 1.0), (0.9, 1.0), KERNEL, KERNEL
        )
        == -1
    )


@pytest.mark.parametrize(
    "counts", [(True, 2), (math.nan, 1), (-1, 2), (0, 0), (2**53 + 1, 1)]
)
def test_invalid_or_unrepresentable_count_panels_refuse(
    counts: tuple[int | float, int | float],
) -> None:
    with pytest.raises(ValueError):
        compare_reveals_direction(counts, OLDER, (1.0, 1.0), (1.0, 1.0), KERNEL, KERNEL)


@pytest.mark.parametrize("digits", [True, -1, 16])
def test_unsupported_rounding_refuses(digits: int) -> None:
    with pytest.raises(ValueError, match="round_digits"):
        compare_reveals_direction(
            YOUNGER, OLDER, (1.0, 1.0), (1.0, 1.0), KERNEL, KERNEL, round_digits=digits
        )


@pytest.mark.parametrize("ppe", [(0.0, 1.0), (math.inf, 1.0), (1.0, -1.0)])
def test_invalid_positive_responses_refuse(ppe: tuple[float, float]) -> None:
    with pytest.raises(ValueError, match="first_ppe"):
        compare_reveals_direction(YOUNGER, OLDER, ppe, (1.0, 1.0), KERNEL, KERNEL)
