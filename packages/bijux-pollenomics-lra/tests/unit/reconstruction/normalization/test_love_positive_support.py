"""Clipped LOVE cover retains surviving taxon support or refuses the draw."""

from __future__ import annotations

from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.composition import (
    LoveCoverDrawError,
    close_love_cover,
    condition_love_cover,
)
from bijux_pollenomics_lra.workflows.local import run_love


def test_conditioned_draw_preserves_status_when_positive_support_is_lost() -> None:
    """A positive raw component must not be reported as a clipped zero."""
    samples = np.array([[[1.0, 1.0, -1.0]], [[5e307, 5e-101, -5e307]]])
    with np.errstate(under="raise"), pytest.raises(LoveCoverDrawError) as error:
        condition_love_cover(samples, np.array([True]))
    assert error.value.reason_code == "positive_love_cover_unresolved"
    assert error.value.draw_status[:, 0].tolist() == ["valid", "support_unresolved"]


def test_close_cover_refuses_vanished_positive_component() -> None:
    """The direct closure helper uses the same positive-support boundary."""
    with np.errstate(under="raise"), pytest.raises(ValidationError) as error:
        close_love_cover(np.array([[[5e307, 5e-101, -5e307]]]), np.array([True]))
    assert error.value.reason_code == "positive_love_cover_unresolved"


def test_representable_subnormal_and_clipped_zero_remain_distinct() -> None:
    """The least positive binary64 value remains present when representable."""
    tiny = np.nextafter(0.0, 1.0)
    samples = np.array([[[1.0, tiny, -1.0]]])
    direct = close_love_cover(samples, np.array([True]))
    conditioned, status = condition_love_cover(samples, np.array([True]))
    np.testing.assert_array_equal(direct, conditioned)
    assert direct[0, 0, 1] == tiny
    assert direct[0, 0, 2] == 0
    assert status[0, 0] == "valid"


def test_extended_positive_component_lost_on_output_conversion_is_refused() -> None:
    """Check the result dtype rather than only the intermediate precision."""
    if np.finfo(np.longdouble).tiny >= np.finfo(float).tiny:
        pytest.skip("Host longdouble has no extended exponent range")
    samples = np.array([[[1, np.longdouble("1e-400"), -1]]], dtype=np.longdouble)
    assert samples[0, 0, 1] > 0
    with pytest.raises(LoveCoverDrawError) as error:
        condition_love_cover(samples, np.array([True]))
    assert error.value.reason_code == "positive_love_cover_unresolved"
    with pytest.raises(ValidationError) as direct_error:
        close_love_cover(samples, np.array([True]))
    assert direct_error.value.reason_code == "positive_love_cover_unresolved"


def test_conservative_refusal_can_include_representable_exact_share() -> None:
    """Two-stage rounding can lose an exact share that rounds to a subnormal."""
    large = np.nextafter(1.0, 0.0)
    tiny = np.nextafter(0.0, 1.0)
    small_exact = Fraction.from_float(float(tiny))
    large_exact = Fraction.from_float(float(large))
    exact_share = small_exact / (2 * large_exact + small_exact)
    assert exact_share > Fraction(1, 2**1075)
    assert float(exact_share) == tiny
    samples = np.array([[[large, large, tiny]]])
    with pytest.raises(LoveCoverDrawError, match="lost during numerical closure"):
        condition_love_cover(samples, np.array([True]))
    with pytest.raises(ValidationError, match="lost during numerical closure"):
        close_love_cover(samples, np.array([True]))


def test_workflow_refuses_lost_support_after_real_analytical_draw(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Synthetic kernels drive the actual analytical and conditioning paths."""
    import bijux_pollenomics_lra.reconstruction.analytical as analytical

    pollen = pd.DataFrame([[0, 1, 1, 1]], columns=["age", "a", "b", "c"])
    params = pd.DataFrame(
        {
            "species": ["a", "b", "c"],
            "fallspeed": [0.02, 0.03, 0.04],
            "ppe": [1e-100, 1e308, 1e-100],
            "ppe.error": [0.0, 0.0, 0.0],
        }
    )
    rings = pd.DataFrame({"inner": [6.0], "outer": [10.0], "mean": [8.0]})
    config = LoveConfig(
        "analytical", "peatland", 100, 10, 1, repeats=1, stochastic=False
    )

    def kernel(
        _speed: float, _kind: str, _diameter: float, _method: str, extent: float
    ) -> float:
        return 1.0 if extent == 100_000 else 1e-308

    monkeypatch.setattr(analytical, "DispersalFactorK", kernel)
    with pytest.raises(LoveCoverDrawError) as error:
        run_love(
            pollen,
            pollen,
            params,
            rings,
            config,
            regional_cover_draws=np.array([[0.0, 0.0, 1.0]]),
        )
    assert error.value.reason_code == "positive_love_cover_unresolved"
    assert error.value.draw_status[0, 0] == "support_unresolved"
