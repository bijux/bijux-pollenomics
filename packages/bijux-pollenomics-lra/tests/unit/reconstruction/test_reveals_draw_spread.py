"""Stored REVEALS draws retain their distinguishable numerical spread."""

from decimal import Decimal, localcontext

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction import regional


def exact_two_point_sd(a: float, b: float) -> float:
    with localcontext() as context:
        context.prec = 800
        return float(
            abs(Decimal.from_float(a) - Decimal.from_float(b)) / Decimal(2).sqrt()
        )


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (1.0, np.nextafter(1.0, 2.0)),
        (0.0, np.nextafter(0.0, 1.0)),
        (1e-200, np.nextafter(1e-200, np.inf)),
        (0.25, 0.75),
    ],
)
def test_two_stored_values_match_independent_high_precision_sd(
    first: float, second: float
) -> None:
    samples = np.array([[first, 0.3], [second, 0.3]])
    actual = regional._unrounded_draw_standard_deviation(samples)
    assert actual[0] == pytest.approx(
        exact_two_point_sd(first, second), rel=4e-16, abs=0
    )
    assert actual[0] > 0
    assert actual[1] == 0


def test_ordinary_draws_remain_consistent_with_standard_sample_sd() -> None:
    samples = np.array([[0.1, 2.0], [0.4, 5.0], [0.9, 8.0], [0.3, 4.0]])
    np.testing.assert_allclose(
        regional._unrounded_draw_standard_deviation(samples),
        np.std(samples, axis=0, ddof=1),
        rtol=5e-16,
        atol=0,
    )


def test_unrounded_reveals_summary_uses_stored_draw_spread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tiny = np.nextafter(0.0, 1.0)
    values = np.array([[0.0, 1.0], [tiny, np.nextafter(1.0, 2.0)]])
    monkeypatch.setattr(regional, "_reveals_cover_batch", lambda *_a, **_k: values)
    params = pd.DataFrame({"ppe": [1.0, 1.0], "ppe.error": [0.0, 0.0]})
    result = regional.REVEALS(
        [10, 1, 1],
        2,
        params,
        deposition=[1, 1],
        stochastic=False,
        draw_precision="unrounded-v1",
        return_samples=True,
    )
    np.testing.assert_array_equal(result["samples"], values)
    assert result["sdsim"][0] == exact_two_point_sd(0.0, tiny)
    assert result["sdsim"][1] == pytest.approx(
        exact_two_point_sd(1.0, values[1, 1]), rel=4e-16
    )


def test_unrepresentable_nonzero_sample_spread_is_refused() -> None:
    tiny = np.nextafter(0.0, 1.0)
    values = np.array([[0.0], [0.0], [0.0], [tiny]])
    with pytest.raises(ValidationError, match="spread cannot be represented"):
        regional._unrounded_draw_standard_deviation(values)


def test_real_reveals_draws_keep_adjacent_stored_result_spread() -> None:
    params = pd.DataFrame({"ppe": [1.0, 1.0], "ppe.error": [0.0, 0.0]})
    ppe_draws = np.array([[1.0, 1.0], [np.nextafter(1.0, 2.0), 1.0]])
    result = regional.REVEALS(
        [10, 1, 1],
        2,
        params,
        deposition=[1, 1],
        ppe_draws=ppe_draws,
        pollen_draws=[[1, 1], [1, 1]],
        draw_precision="unrounded-v1",
        return_samples=True,
    )
    samples = result["samples"]
    assert samples[0, 1] != samples[1, 1]
    for column in range(2):
        expected = exact_two_point_sd(
            float(samples[0, column]), float(samples[1, column])
        )
        assert result["sdsim"][column] == pytest.approx(expected, rel=4e-16, abs=0)
