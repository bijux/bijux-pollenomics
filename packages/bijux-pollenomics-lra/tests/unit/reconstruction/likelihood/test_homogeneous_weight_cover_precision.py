"""Weights and cover retain nonzero source support through conversion."""

from decimal import Decimal
from fractions import Fraction
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.likelihood.homogeneous_likelihood import (
    fit_homogeneous_likelihood,
    homogeneous_cover_to_mixture,
)


@pytest.mark.parametrize(
    "tiny",
    [
        "-1e-400",
        "1e-400",
        Decimal("-1e-400"),
        Decimal("1e-400"),
        Fraction(-1, 10**400),
        Fraction(1, 10**400),
    ],
)
@pytest.mark.parametrize(
    "container",
    [
        list,
        tuple,
        lambda x: np.asarray(x, dtype=object),
        lambda x: np.ma.array(x, mask=False, dtype=object),
        pd.Series,
        lambda x: pd.Index(x, dtype=object),
        lambda x: pd.array(x, dtype=object),
    ],
)
def test_lost_source_weight_or_cover_refuses(tiny: Any, container: Any) -> None:
    values = container([tiny, 1])
    with pytest.raises(ValidationError, match="rounded to zero"):
        fit_homogeneous_likelihood(values, [1, 1], [0, 0])
    with pytest.raises(ValidationError, match="rounded to zero"):
        homogeneous_cover_to_mixture(values, [1, 1], [0, 0])


def test_zero_and_representable_subnormal_keep_source_support() -> None:
    assert fit_homogeneous_likelihood([0, 1], [1, 1], [0, 0]).cover.tolist() == [0, 1]
    assert homogeneous_cover_to_mixture([0, 1], [1, 1], [0, 0]).tolist() == [0, 1]
    assert homogeneous_cover_to_mixture([5e-324, 1], [1, 1], [0, 0])[0] == 5e-324
    assert fit_homogeneous_likelihood([5e-324, 1], [1, 1], [0, 0]).cover[0] == 5e-324


class StatefulFloat(float):
    calls = 0

    def __float__(self) -> float:
        self.calls += 1
        return super().__float__()


@pytest.mark.parametrize(
    "container",
    [list, lambda x: pd.Index(x, dtype=object), lambda x: pd.array(x, dtype=object)],
)
def test_opaque_values_are_not_reconverted(container: Any) -> None:
    value = StatefulFloat(0.5)
    fit_homogeneous_likelihood(container([value, 0.5]), [1, 1], [0, 0])
    assert value.calls == 1
    other = StatefulFloat(0.5)
    homogeneous_cover_to_mixture(container([other, 0.5]), [1, 1], [0, 0])
    assert other.calls == 1


def test_unresolved_masks_remain_refused() -> None:
    values = np.ma.array([0, 1], mask=[True, False])
    with pytest.raises(ValidationError, match="masked"):
        fit_homogeneous_likelihood(values, [1, 1], [0, 0])
    with pytest.raises(ValidationError, match="masked"):
        homogeneous_cover_to_mixture(values, [1, 1], [0, 0])


def test_extended_floating_support_loss_refuses_when_supported() -> None:
    if np.finfo(np.longdouble).minexp >= -1074:
        pytest.skip("platform longdouble cannot represent this value")
    values = np.array([np.longdouble("1e-400"), 1], dtype=np.longdouble)
    with pytest.raises(ValidationError, match="rounded to zero"):
        fit_homogeneous_likelihood(values, [1, 1], [0, 0])
    with pytest.raises(ValidationError, match="rounded to zero"):
        homogeneous_cover_to_mixture(values, [1, 1], [0, 0])
