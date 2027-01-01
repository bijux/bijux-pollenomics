"""Positive observed taxa must survive finite covariance correction arithmetic."""

from collections.abc import Sequence
from typing import Literal
import warnings

import numpy as np
from numpy.typing import NDArray
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    FixedSiteCovariance,
    fixed_site_cover_covariance,
)
from bijux_pollenomics_lra.reconstruction.joint_fixed_site_covariance import (
    ConditionalResultInput,
    CountSupport,
    JointFixedSiteCovariance,
    joint_fixed_site_covariance,
)


def evaluate(
    consumer: Literal["fixed", "joint"],
    counts: Sequence[int],
    deposition: Sequence[float],
    ppe: Sequence[float],
    measured: Sequence[bool] | None = None,
    ppe_covariance: Sequence[Sequence[float]] | None = None,
) -> FixedSiteCovariance | JointFixedSiteCovariance:
    count_array: NDArray[np.int64] = np.array(counts)
    measured_array: NDArray[np.bool_] = (
        np.ones(2, dtype=bool) if measured is None else np.array(measured)
    )
    covariance = (
        np.zeros((2, 2)) if ppe_covariance is None else np.array(ppe_covariance)
    )
    if consumer == "fixed":
        return fixed_site_cover_covariance(
            count_array[None, :],
            np.array([deposition]),
            np.array(ppe),
            covariance,
            taxon_measured=measured_array[None, :],
        )
    item = ConditionalResultInput(
        "observed-panel",
        CountSupport(1, 1, 1, 0, 100, "a" * 64),
        ("a", "b"),
        count_array,
        np.array(deposition),
        measured_array,
    )
    return joint_fixed_site_covariance(
        (item,),
        parameter_ids=("a", "b"),
        ppe=np.array(ppe),
        ppe_covariance=covariance,
        assume_disjoint_window_count_independence=False,
        assume_distinct_unit_count_independence=False,
    )


@pytest.mark.parametrize("consumer", ["fixed", "joint"])
@pytest.mark.parametrize(
    ("deposition", "ppe"),
    [
        ([1e200, 1e200], [1e200, 1e100]),
        ([1e308, 1e308], [10.0, 0.1]),
        ([1e-200, 1e-200], [1e-200, 1e-100]),
    ],
)
def test_unrepresentable_correction_factors_refuse_without_losing_taxa(
    consumer: Literal["fixed", "joint"],
    deposition: Sequence[float],
    ppe: Sequence[float],
) -> None:
    # The source values are finite; their product/reciprocal can lose the
    # positive observed support or produce a nonfinite correction derivative.
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with pytest.raises(ValidationError, match="correction factors"):
            evaluate(consumer, [30, 70], deposition, ppe)


@pytest.mark.parametrize("consumer", ["fixed", "joint"])
@pytest.mark.parametrize(
    ("counts", "deposition"), [([30, 70], [1e308, 1e308]), ([1, 1], [2e-308, 2e-308])]
)
def test_representable_extreme_factors_retain_exact_binomial_profile(
    consumer: Literal["fixed", "joint"],
    counts: Sequence[int],
    deposition: Sequence[float],
) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with np.errstate(all="raise"):
            out = evaluate(consumer, counts, deposition, [1, 1])
    total = sum(counts)
    probability = counts[0] / total
    variance = probability * (1 - probability) / total
    np.testing.assert_allclose(out.cover, [probability, 1 - probability], rtol=3e-15)
    np.testing.assert_allclose(
        out.counting_covariance,
        np.array([[variance, -variance], [-variance, variance]]),
        rtol=3e-15,
    )


@pytest.mark.parametrize("consumer", ["fixed", "joint"])
def test_observed_zero_retains_its_finite_parameter_axis(
    consumer: Literal["fixed", "joint"],
) -> None:
    out = evaluate(consumer, [0, 70], [1, 1], [1, 1])
    np.testing.assert_array_equal(out.cover, [0, 1])
    np.testing.assert_array_equal(out.counting_covariance, np.zeros((2, 2)))


@pytest.mark.parametrize("consumer", ["fixed", "joint"])
def test_unmeasured_taxon_refuses_before_extreme_arithmetic(
    consumer: Literal["fixed", "joint"],
) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with pytest.raises(ValidationError, match="[Uu]nmeasured|measured"):
            evaluate(
                consumer, [30, 70], [1e308, 1e308], [10, 0.1], measured=[False, True]
            )


@pytest.mark.parametrize("consumer", ["fixed", "joint"])
@pytest.mark.parametrize(
    ("counts", "deposition", "ppe", "covariance", "refusal"),
    [
        (
            [1, 1],
            [1e-308, 1e-308],
            [1, 1],
            [[1, 0], [0, 1]],
            (
                "Fixed-site corrected total is invalid",
                "Joint corrected count total is invalid",
            ),
        ),
        (
            [0, 1],
            [1e-308, 1e308],
            [1, 1],
            [[1, 0], [0, 1]],
            (
                "Fixed-site count derivatives are not finite",
                "Joint conditional derivatives are not finite",
            ),
        ),
        (
            [1, 1],
            [1e308, 1e308],
            [5e-324, 5e-324],
            [[1, 0], [0, 1]],
            (
                "PPE covariance derivative is not finite",
                "PPE covariance derivative is not finite",
            ),
        ),
        (
            [1, 1],
            [1e200, 1e200],
            [1e-200, 1e-200],
            [[1e200, 0], [0, 1e200]],
            (
                "Covariance intermediate is not finite",
                "Covariance intermediate is not finite",
            ),
        ),
        (
            [1, 1],
            [1e308, 1e-308],
            [1, 1],
            [[0, 0], [0, 0]],
            (
                "Fixed-site positive cover is not representable",
                "Joint positive cover is not representable",
            ),
        ),
    ],
    ids=[
        "corrected-total",
        "zero-count-derivative",
        "ppe-derivative",
        "covariance",
        "positive-cover-underflow",
    ],
)
def test_finite_inputs_with_unrepresentable_covariance_arithmetic_refuse(
    consumer: Literal["fixed", "joint"],
    counts: Sequence[int],
    deposition: Sequence[float],
    ppe: Sequence[float],
    covariance: Sequence[Sequence[float]],
    refusal: tuple[str, str],
) -> None:
    # The API owns its numerical-domain refusal even when the caller raises
    # on NumPy warnings. No partial composition or nonfinite derivative leaks.
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with np.errstate(all="raise"), pytest.raises(ValidationError) as failure:
            evaluate(consumer, counts, deposition, ppe, ppe_covariance=covariance)
    assert str(failure.value) == refusal[consumer == "joint"]
    assert failure.value.reason_code == "invalid_input"


@pytest.mark.parametrize("consumer", ["fixed", "joint"])
def test_covariance_refuses_unresolved_variance_even_when_cover_is_representable(
    consumer: Literal["fixed", "joint"],
) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with (
            np.errstate(all="raise"),
            pytest.raises(ValidationError, match="marginal variance lost resolution"),
        ):
            evaluate(consumer, [1, 1], [1e308, 1], [1, 1])


@pytest.mark.parametrize("consumer", ["fixed", "joint"])
def test_ppe_covariance_rejects_impossible_correlation_across_scales(
    consumer: Literal["fixed", "joint"],
) -> None:
    with pytest.raises(ValidationError, match="covariance"):
        evaluate(
            consumer,
            [30, 70],
            [1.0, 1.0],
            [1.0, 1.0],
            ppe_covariance=[[1.0, 1e-14], [1e-14, 1e-30]],
        )


@pytest.mark.parametrize("consumer", ["fixed", "joint"])
@pytest.mark.parametrize("field", ["counts", "deposition", "ppe"])
def test_masked_covariance_input_reports_the_responsible_field(
    consumer: Literal["fixed", "joint"], field: str
) -> None:
    """A neighbouring invalid input must not satisfy the wrong field's check."""
    counts = np.array([30, 70])
    deposition = np.array([1.0, 1.0])
    ppe = np.array([1.0, 1.0])
    measured = np.ones(2, dtype=bool)
    if field == "counts":
        counts = np.ma.array(counts, mask=[True, False])
    elif field == "deposition":
        deposition = np.ma.array(deposition, mask=[True, False])
    else:
        ppe = np.ma.array(ppe, mask=[True, False])

    with pytest.raises(
        ValidationError,
        match=rf"^{field} contains masked, unresolved missing values$",
    ) as failure:
        if consumer == "fixed":
            fixed_site_cover_covariance(
                counts[None, :],
                deposition[None, :],
                ppe,
                np.zeros((2, 2)),
                taxon_measured=measured[None, :],
            )
        else:
            joint_fixed_site_covariance(
                (
                    ConditionalResultInput(
                        "observed-panel",
                        CountSupport(1, 1, 1, 0, 100, "a" * 64),
                        ("a", "b"),
                        counts,
                        deposition,
                        measured,
                    ),
                ),
                parameter_ids=("a", "b"),
                ppe=ppe,
                ppe_covariance=np.zeros((2, 2)),
                assume_disjoint_window_count_independence=False,
                assume_distinct_unit_count_independence=False,
            )
    assert failure.value.reason_code == "invalid_input"
