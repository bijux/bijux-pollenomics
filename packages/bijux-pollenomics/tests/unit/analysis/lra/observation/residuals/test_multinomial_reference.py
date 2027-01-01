from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.residuals.forward_residuals import (
    ResidualInput,
)
from bijux_pollenomics.analysis.lra.observation.residuals.multinomial_reference import (
    joint_positive_reference,
)


def _record(
    taxa: tuple[str, ...], counts: tuple[int, ...], predicted: tuple[Q, ...]
) -> ResidualInput:
    return ResidualInput(
        "sample", "background", "basin", "window", taxa, counts, predicted
    )


def test_reference_agrees_with_binomial_enumeration() -> None:
    record = _record(("a", "b"), (1, 3), (Q(1, 2), Q(1, 2)))
    assert record.signed[0] > 0
    assert joint_positive_reference(record, ("a",), (Q(1, 2), Q(1, 2))) == Q(5, 16)
    assert joint_positive_reference(record, ("a", "b"), (Q(1, 2), Q(1, 2))) == 0


def test_coordinated_low_abundance_and_good_fit_controls() -> None:
    taxa = ("a", "b", "c", "d", "background")
    counts = (1, 1, 1, 1, 96)
    reference = (Q(1, 100),) * 4 + (Q(96, 100),)
    record = _record(taxa, counts, (Q(2, 100),) * 4 + (Q(92, 100),))
    assert all(value > 0 for value in record.signed[:4])
    assert sum(record.signed) == 0
    assert record.total_variation == Q(4, 100)
    assert 0 < joint_positive_reference(record, taxa[:4], reference) < 1
    good = _record(taxa, counts, reference)
    assert good.signed == (Q(0),) * 5


def test_invalid_references_and_resource_limit() -> None:
    record = _record(("a", "b"), (1, 3), (Q(1, 2), Q(1, 2)))
    with pytest.raises(ValueError):
        joint_positive_reference(record, ("a", "a"), (Q(1, 2), Q(1, 2)))
    with pytest.raises(ValueError):
        joint_positive_reference(record, ("a",), (Q(1, 2), Q(1, 3)))
    big = _record(("a", "b"), (501, 0), (Q(1, 2), Q(1, 2)))
    with pytest.raises(ValueError):
        joint_positive_reference(big, ("a",), (Q(1, 2), Q(1, 2)))
