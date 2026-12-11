"""Synthetic consumer controls for the conditional shared-PPE sign relation."""

from fractions import Fraction

import pytest

from bijux_pollenomics_lra.reconstruction.regional import reveals_cover


def _exact_sign(
    first: tuple[int, int], second: tuple[int, int], deposition: tuple[int, int]
) -> int:
    a, b = (Fraction(n, k) for n, k in zip(first, deposition, strict=True))
    c, d = (Fraction(n, k) for n, k in zip(second, deposition, strict=True))
    cross = c * b - a * d
    return (cross > 0) - (cross < 0)


@pytest.mark.parametrize(
    "first,second,expected",
    [
        ((2, 3), (4, 1), 1),
        ((4, 1), (2, 3), -1),
        ((2, 3), (4, 6), 0),
        ((0, 3), (1, 0), 1),
    ],
)
def test_shared_ppe_sign_matches_real_reveals_consumer(
    first: tuple[int, int], second: tuple[int, int], expected: int
) -> None:
    deposition = (2, 3)
    assert _exact_sign(first, second, deposition) == expected
    for ppe in ((1, 2), (50, 1), (1, 50)):
        left = reveals_cover(first, ppe, deposition, round_digits=None)[0]
        right = reveals_cover(second, ppe, deposition, round_digits=None)[0]
        difference = right - left
        if expected == 0:
            assert difference == pytest.approx(0, abs=1e-13)
        else:
            assert difference * expected > 0


def test_changed_ppe_or_deposition_can_reverse_a_tied_count_comparison() -> None:
    counts = (1, 1)
    first = reveals_cover(counts, (1, 100), (1, 1), round_digits=None)[0]
    second = reveals_cover(counts, (100, 1), (1, 1), round_digits=None)[0]
    assert second < first
    first = reveals_cover(counts, (1, 1), (1, 100), round_digits=None)[0]
    second = reveals_cover(counts, (1, 1), (100, 1), round_digits=None)[0]
    assert second < first


def test_empty_sample_is_not_a_closed_composition() -> None:
    with pytest.raises(ValueError, match="Pollen total must be positive"):
        reveals_cover((0, 0), (1, 1), (2, 3), round_digits=None)
