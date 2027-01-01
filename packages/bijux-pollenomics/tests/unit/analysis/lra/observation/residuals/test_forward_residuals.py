"""Synthetic fitted-data controls with exact residual support."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.residuals.forward_residuals import (
    ResidualInput,
)


def test_global_closure_hides_coordinated_indicator_error() -> None:
    labels = ("cereal-a", "cereal-b", "open-a", "open-b", "background")
    observed = (1, 1, 1, 1, 96)
    fit = ResidualInput(
        "sample",
        "background",
        "basin",
        "window",
        labels,
        observed,
        (F(2, 100), F(2, 100), F(2, 100), F(2, 100), F(92, 100)),
    )
    assert fit.effort == 100
    assert fit.signed == (F(1, 100), F(1, 100), F(1, 100), F(1, 100), F(-4, 100))
    assert sum(fit.signed, F(0)) == 0
    assert fit.total_variation == F(4, 100)
    assert fit.group_signed(labels[:4]) == F(4, 100)
    exact = ResidualInput(
        "sample",
        "background",
        "basin",
        "window",
        labels,
        observed,
        tuple(F(x, 100) for x in observed),
    )
    assert exact.total_variation == exact.group_signed(labels[:4]) == 0


def test_unknown_axes_missing_provenance_and_nonclosed_predictions_refuse() -> None:
    valid = ResidualInput("s", "b", "g", "w", ("a", "b"), (1, 1), (F(1, 2), F(1, 2)))
    with pytest.raises(ValueError, match="indicator"):
        valid.group_signed(("missing",))
    with pytest.raises(ValueError, match="matched identities"):
        ResidualInput("s", " ", "g", "w", ("a",), (1,), (F(1),))
    with pytest.raises(ValueError, match="matched identities"):
        ResidualInput("s", "b", "g", "w", ("a",), (1,), (F(1, 2),))


def test_forward_deposition_round_trip_and_perturbed_kernel() -> None:
    forward_deposition = pytest.importorskip(
        "bijux_pollenomics_lra.api"
    ).forward_deposition

    def residual_for(kernel: list[list[float]]) -> ResidualInput:
        result = forward_deposition([0.5, 0.5], [0.0, 0.0], kernel, [1.0], [1.0, 1.0])
        return ResidualInput(
            "sample",
            "background",
            "basin",
            "window",
            ("a", "b"),
            (1, 1),
            tuple(F.from_float(float(value)) for value in result.pollen_fraction),
        )

    matched = residual_for([[1.0, 1.0]])
    perturbed = residual_for([[3.0, 1.0]])
    assert matched.signed == (F(0), F(0))
    assert perturbed.signed == (F(1, 4), F(-1, 4))
    assert perturbed.total_variation == F(1, 4)


def test_same_pollen_residual_does_not_identify_vegetation_context() -> None:
    from bijux_pollenomics.analysis.lra.vegetation.diversity import normalized_response

    # Different cover/productivity pairs have the same closed pollen prediction.
    first = normalized_response((F(1, 2), F(1, 2)), (F(1), F(1)))
    second = normalized_response((F(1, 4), F(3, 4)), (F(3), F(1)))
    assert first == second == (F(1, 2), F(1, 2))
    residuals = tuple(
        ResidualInput(
            "sample", "background", "basin", "window", ("a", "b"), (1, 1), prediction
        )
        for prediction in (first, second)
    )
    assert residuals[0].signed == residuals[1].signed == (F(0), F(0))
    assert residuals[0].total_variation == residuals[1].total_variation == 0
