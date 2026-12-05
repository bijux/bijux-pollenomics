"""Preserve regional deposition support before binary64 conversion."""

from decimal import Decimal
from fractions import Fraction
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.likelihood.homogeneous_likelihood import (
    fit_homogeneous_likelihood,
    homogeneous_vertices,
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
    ],
)
def test_regional_source_support_loss_refuses(tiny: Any, container: Any) -> None:
    regional = container([tiny, 1])
    with pytest.raises(ValidationError, match="rounded to zero"):
        homogeneous_vertices([1, 1], regional)
    with pytest.raises(ValidationError, match="rounded to zero"):
        fit_homogeneous_likelihood([1, 1], [1, 1], regional)


def test_zero_and_representable_subnormal_keep_existing_support() -> None:
    vertices, _ = homogeneous_vertices([1, 1], [0, 1])
    assert vertices[0, 1] == 0
    vertices, _ = homogeneous_vertices([1, 1], [5e-324, 0])
    assert vertices[0, 1] == 5e-324


class StatefulFloat(float):
    calls = 0

    def __float__(self) -> float:
        self.calls += 1
        return super().__float__()


def test_opaque_regional_scalar_is_converted_once() -> None:
    value = StatefulFloat(0.5)
    homogeneous_vertices([1, 1], [value, 0.5])
    assert value.calls == 1


def test_unresolved_mask_remains_refused() -> None:
    with pytest.raises(ValidationError, match="masked"):
        homogeneous_vertices([1, 1], np.ma.array([0, 1], mask=[True, False]))


@pytest.mark.parametrize(
    "factory",
    [lambda x: pd.Index(x, dtype=object), lambda x: pd.array(x, dtype=object)],
)
def test_pandas_array_likes_do_not_hide_lost_support(factory: Any) -> None:
    with pytest.raises(ValidationError, match="rounded to zero"):
        homogeneous_vertices([1, 1], factory([Decimal("-1e-400"), 1]))
    with pytest.raises(ValidationError, match="rounded to zero"):
        fit_homogeneous_likelihood([1, 1], [1, 1], factory([Fraction(1, 10**400), 1]))


def test_pandas_array_like_opaque_scalar_is_converted_once() -> None:
    value = StatefulFloat(0.5)
    homogeneous_vertices([1, 1], pd.Index([value, 0.5], dtype=object))
    assert value.calls == 1
