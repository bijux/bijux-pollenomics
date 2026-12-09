"""Preserve detectable source uncertainty before shared-PPE draws."""

from collections.abc import Callable
from decimal import Decimal
from fractions import Fraction
from typing import cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import fit_shared_ppe_likelihood
from bijux_pollenomics_lra.models.errors import ValidationError


def _fit(sd: object, covariance: object = ((0, 0), (0, 0))) -> object:
    return fit_shared_ppe_likelihood(
        [9, 6],
        [8, 7],
        [2, 3],
        sd,
        covariance,
        [0.4, 0.6],
        [[0.8, 0.7], [0, 0], [0.2, 0.3]],
        [1, 1, 1],
        draws=3,
        seed=0,
    )


@pytest.mark.parametrize(
    "value", [Decimal("1e-400"), Decimal("-1e-400"), Fraction(1, 10**400), "1e-400"]
)
@pytest.mark.parametrize(
    "container",
    [
        list,
        tuple,
        lambda x: np.array(x, dtype=object),
        lambda x: np.ma.array(x, dtype=object),
        pd.Series,
        pd.Index,
    ],
)
@pytest.mark.parametrize("position", [0, 1])
def test_source_sd_lost_to_zero_refuses_before_rng(
    value: object,
    container: Callable[[list[object]], object],
    position: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    values: list[object] = [0, 0]
    values[position] = value
    monkeypatch.setattr(
        np.random, "default_rng", lambda *args: pytest.fail("RNG reached")
    )
    with pytest.raises(ValidationError, match="ppe_sd"):
        _fit(container(values))


def test_zero_uncertainty_is_still_accepted() -> None:
    result = _fit([Decimal("0"), Decimal("0")])
    assert result is not None


def test_opaque_sd_is_not_reconverted_by_inspection() -> None:
    calls: list[int] = []

    class Opaque:
        def __float__(self) -> float:
            calls.append(1)
            return 0.0

    _fit([Opaque(), 0])
    assert len(calls) == 1


@pytest.mark.parametrize(
    "value", [Decimal("1e-400"), Decimal("-1e-400"), Fraction(1, 10**400), "1e-400"]
)
@pytest.mark.parametrize(
    "container",
    [
        list,
        tuple,
        lambda x: np.array(x, dtype=object),
        lambda x: np.ma.array(x, dtype=object),
        pd.DataFrame,
    ],
)
@pytest.mark.parametrize("position", [(0, 0), (0, 1), (1, 0), (1, 1)])
def test_source_covariance_lost_to_zero_refuses_before_rng(
    value: object,
    container: Callable[[list[list[object]]], object],
    position: tuple[int, int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    values: list[list[object]] = [[0, 0], [0, 0]]
    values[position[0]][position[1]] = value
    monkeypatch.setattr(
        np.random, "default_rng", lambda *args: pytest.fail("RNG reached")
    )
    with pytest.raises(ValidationError, match="ppe_covariance"):
        _fit([0, 0], container(values))


def test_opaque_covariance_is_not_reconverted_by_inspection() -> None:
    calls: list[int] = []

    class Opaque:
        def __float__(self) -> float:
            calls.append(1)
            return 0.0

    _fit([0, 0], [[Opaque(), 0], [0, 0]])
    assert len(calls) == 1


@pytest.mark.parametrize("field", ["sd", "covariance"])
def test_masked_uncertainty_still_refuses(field: str) -> None:
    masked = np.ma.array([0, 0] if field == "sd" else [[0, 0], [0, 0]], mask=True)
    with pytest.raises(ValidationError, match="mask"):
        _fit(
            masked if field == "sd" else [0, 0],
            masked if field == "covariance" else [[0, 0], [0, 0]],
        )


def test_representable_subnormal_sd_reaches_existing_variance_guard() -> None:
    with pytest.raises(ValidationError) as error:
        _fit([np.nextafter(0.0, 1.0), 0])
    assert error.value.reason_code == "ppe_variance_not_representable"


def test_wrong_covariance_shape_keeps_existing_refusal() -> None:
    with pytest.raises(ValidationError, match="declared diagonal covariance"):
        _fit([0, 0], [[Decimal("1e-400"), 0]])


@pytest.mark.parametrize("kind", ["array", "pandas", "nested_arrays", "index"])
def test_source_mutation_during_conversion_does_not_invent_lost_sd(
    kind: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Preserve the original zero when an opaque scalar mutates its owner."""

    class Mutator:
        def __float__(self) -> float:
            backing[1] = Decimal("1e-400")
            return 0.0

    backing = np.array([Mutator(), 0], dtype=object)
    source: object
    if kind == "array":
        source = backing
    elif kind == "pandas":
        source = pd.Series(backing, copy=False)
    elif kind == "index":
        source = pd.Index(backing, copy=False)
    else:
        # Nested array rows are meaningful for the covariance matrix.
        source = [backing, np.array([0, 0], dtype=object)]

    class ReachedRandom(Exception):
        pass

    monkeypatch.setattr(
        np.random, "default_rng", lambda *_: (_ for _ in ()).throw(ReachedRandom())
    )
    with pytest.raises(ReachedRandom):
        if kind == "nested_arrays":
            _fit([0, 0], source)
        else:
            _fit(source)


@pytest.mark.parametrize("field", ["sd", "covariance"])
def test_nominal_axis_conversion_cannot_erase_uncertainty(field: str) -> None:
    """Capture both uncertainty fields before converting the nominal axis."""
    sd: list[object] = [0, 0]
    covariance: list[list[object]] = [[0, 0], [0, 0]]
    if field == "sd":
        sd[1] = Decimal("1e-400")
    else:
        covariance[1][1] = Decimal("1e-400")

    class Mutator:
        def __float__(self) -> float:
            sd[1] = 0
            covariance[1][1] = 0
            return 2.0

    with pytest.raises(ValidationError, match="ppe_sd|ppe_covariance"):
        fit_shared_ppe_likelihood(
            [9, 6],
            [8, 7],
            [Mutator(), 3],
            sd,
            covariance,
            [0.4, 0.6],
            [[0.8, 0.7], [0, 0], [0.2, 0.3]],
            [1, 1, 1],
            draws=3,
            seed=0,
        )


def test_sd_conversion_cannot_erase_covariance() -> None:
    """Capture covariance before converting any opaque SD element."""
    covariance: list[list[object]] = [[0, 0], [0, Decimal("1e-400")]]

    class Mutator:
        def __float__(self) -> float:
            covariance[1][1] = 0
            return 0.0

    with pytest.raises(ValidationError, match="ppe_covariance"):
        _fit([Mutator(), 0], covariance)


def test_opaque_nominal_container_cannot_change_uncertainty() -> None:
    """Snapshot recognized uncertainty even when the nominal axis is opaque."""
    sd: list[object] = [0, Decimal("1e-400")]

    class Nominal:
        def __array__(self, dtype: object = None, copy: object = None) -> np.ndarray:
            sd[1] = 0
            return np.asarray([2.0, 3.0])

    with pytest.raises(ValidationError, match="ppe_sd"):
        fit_shared_ppe_likelihood(
            [9, 6],
            [8, 7],
            Nominal(),
            sd,
            [[0, 0], [0, 0]],
            [0.4, 0.6],
            [[0.8, 0.7], [0, 0], [0.2, 0.3]],
            [1, 1, 1],
            draws=3,
            seed=0,
        )


def test_scalar_nominal_array_keeps_validation_error() -> None:
    """A zero-dimensional axis is refused through the ordinary vector check."""
    with pytest.raises(ValidationError, match="ppe_mean"):
        fit_shared_ppe_likelihood(
            [9, 6],
            [8, 7],
            np.asarray(2.0),
            [0, 0],
            [[0, 0], [0, 0]],
            [0.4, 0.6],
            [[0.8, 0.7], [0, 0], [0.2, 0.3]],
            [1, 1, 1],
            draws=3,
            seed=0,
        )


@pytest.mark.parametrize("budget", [None, "not-a-number", True, 0, 1.5])
def test_invalid_matrix_budget_keeps_validation_error(budget: object) -> None:
    """Reject invalid allocation limits before inspecting uncertainty."""
    with pytest.raises(ValidationError, match="max_matrix_bytes"):
        fit_shared_ppe_likelihood(
            [9, 6],
            [8, 7],
            [2, 3],
            [0, 0],
            [[0, 0], [0, 0]],
            [0.4, 0.6],
            [[0.8, 0.7], [0, 0], [0.2, 0.3]],
            [1, 1, 1],
            draws=3,
            seed=0,
            max_matrix_bytes=cast(int, budget),
        )


@pytest.mark.parametrize("field", ["sd", "covariance"])
@pytest.mark.parametrize("masked", [False, True])
def test_zero_dimensional_scalar_array_cannot_hide_uncertainty(
    field: str, masked: bool
) -> None:
    """Inspect a scalar array accepted by NumPy before its value rounds to zero."""
    value = np.array(Decimal("1e-400"), dtype=object)
    if masked:
        value = np.ma.array(value, mask=False)
    if field == "sd":
        with pytest.raises(ValidationError, match="ppe_sd"):
            _fit([value, 0])
    else:
        with pytest.raises(ValidationError, match="ppe_covariance"):
            _fit([0, 0], [[value, 0], [0, 0]])


@pytest.mark.parametrize("kind", ["array", "series", "index", "frame"])
def test_nested_scalar_source_is_detached_before_nominal_conversion(kind: str) -> None:
    """Preserve nested scalar arrays when a nominal scalar mutates the source."""
    inner = np.array(Decimal("1e-400"), dtype=object)
    if kind == "frame":
        backing = np.empty((2, 2), dtype=object)
        backing[:] = 0
        backing[1, 1] = inner
        sd: object = [0, 0]
        covariance: object = pd.DataFrame(backing, copy=False)
    else:
        backing = np.empty(2, dtype=object)
        backing[:] = [inner, 0]
        sd = {
            "array": lambda: backing,
            "series": lambda: pd.Series(backing, copy=False),
            "index": lambda: pd.Index(backing, copy=False),
        }[kind]()
        covariance = [[0, 0], [0, 0]]

    class Mutator:
        def __float__(self) -> float:
            inner[()] = 0
            return 2.0

    with pytest.raises(ValidationError, match="ppe_sd|ppe_covariance"):
        fit_shared_ppe_likelihood(
            [9, 6],
            [8, 7],
            [Mutator(), 3],
            sd,
            covariance,
            [0.4, 0.6],
            [[0.8, 0.7], [0, 0], [0.2, 0.3]],
            [1, 1, 1],
            draws=3,
            seed=0,
        )


def test_cyclic_uncertainty_is_refused_without_unbounded_traversal() -> None:
    """A cyclic object array must not trap source inspection."""
    from bijux_pollenomics_lra.reconstruction.likelihood.shared_ppe_likelihood import (
        _snapshot_uncertainty,
    )

    source = np.empty(2, dtype=object)
    source[0] = source
    source[1] = 0
    with pytest.raises(ValidationError):
        _snapshot_uncertainty(source, (2,))


def test_nested_array_snapshot_respects_traversal_budget() -> None:
    """Reject an oversized nested buffer before attempting its copy."""
    from bijux_pollenomics_lra.reconstruction.likelihood.shared_ppe_likelihood import (
        _snapshot_uncertainty,
    )

    source = np.empty(2, dtype=object)
    source[0] = np.zeros(100_000)
    source[1] = 0
    with pytest.raises(ValidationError, match="budget"):
        _snapshot_uncertainty(source, (2,))
