"""Check the finite conditional pollen-grain resampling calculation."""

from __future__ import annotations

from fractions import Fraction
import os
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    grain_resampling,
    sample_weighting,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    read_contributions,
)


def _contains(bounds: dict[str, str], value: Fraction) -> bool:
    return Fraction(bounds["lower"]) <= value <= Fraction(bounds["upper"])


def test_two_grains_use_binomial_multiplicity_and_population_variance() -> None:
    result = grain_resampling.grain_resampling([1, 1], [1.0, 1.0], [1.0, 1.0])
    assert result["outcomes"] == 3
    assert result["probability_mass"] == "1"
    assert _contains(result["betula_mean_percent"], Fraction(50))
    assert _contains(
        result["betula_population_variance_percent_squared"], Fraction(1250)
    )
    # Equal outcome weighting would instead report a population variance of 5000/3.
    assert not _contains(
        result["betula_population_variance_percent_squared"], Fraction(5000, 3)
    )


def test_binary_probability_is_not_replaced_by_exact_count_fraction() -> None:
    result = grain_resampling.grain_resampling([1, 2], [1.0, 1.0], [1.0, 1.0])
    probability = Fraction.from_float(
        float.fromhex(result["first_probability_binary64"])
    )
    assert probability != Fraction(1, 3)
    assert _contains(result["betula_mean_percent"], 100 * probability)


@pytest.mark.parametrize(
    ("counts", "factors", "ppe"),
    [
        ([0, 0], [1.0, 1.0], [1.0, 1.0]),
        ([676, 1], [1.0, 1.0], [1.0, 1.0]),
        ([True, 1], [1.0, 1.0], [1.0, 1.0]),
        ([1, 1], [0.0, 1.0], [1.0, 1.0]),
        ([1, 1], [1e-300, 1.0], [1.0, 1.0]),
    ],
)
def test_refuses_invalid_or_unbounded_profile(
    counts: list[int], factors: list[float], ppe: list[float]
) -> None:
    with pytest.raises(ValueError):
        grain_resampling.grain_resampling(counts, factors, ppe)


def test_seeded_owner_draw_disagreement_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        grain_resampling,
        "rmultinom_reveals",
        lambda n, pollen, rng: np.zeros((2, n)),
    )
    with pytest.raises(ValueError, match="seeded NumPy replay differs"):
        grain_resampling.grain_resampling([1, 2], [1.0, 1.0], [1.0, 1.0])


def test_retained_bokesjon_grain_law_is_opt_in(tmp_path: Path) -> None:
    selected = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if selected is None:
        pytest.skip("public source checkout was not selected")
    result = sample_weighting.run(
        Path(selected), tmp_path / "comparison", grain_resampling=True
    )
    law = result["grain_resampling"]
    assert law["sample_size"] == 675
    assert law["outcomes"] == 676
    assert law["probability_mass"] == "1"
    assert law["seeded_replay"]["draws"] == 64
    assert Fraction(law["betula_mean_percent"]["lower"]) <= Fraction(
        law["betula_mean_percent"]["upper"]
    )
    assert "owner_resampling" not in result


@pytest.mark.parametrize(("counts", "expected"), [([0, 2], 0), ([2, 0], 100)])
def test_zero_component_has_degenerate_exact_law(
    counts: list[int], expected: int
) -> None:
    result = grain_resampling.grain_resampling(counts, [1.0, 1.0], [1.0, 1.0])
    assert _contains(result["betula_mean_percent"], Fraction(expected))
    assert _contains(result["betula_population_variance_percent_squared"], Fraction())


def test_model_factor_axes_change_the_exact_result() -> None:
    first = grain_resampling.grain_resampling([1, 2], [1.0, 1.0], [1.0, 2.0])
    swapped = grain_resampling.grain_resampling([1, 2], [1.0, 1.0], [2.0, 1.0])
    assert Fraction(first["betula_mean_percent"]["lower"]) > Fraction(
        swapped["betula_mean_percent"]["upper"]
    )


def test_changed_source_during_grain_calculation_refuses_completion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selected = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if selected is None:
        pytest.skip("public source checkout was not selected")
    original = read_contributions
    calls = 0

    def changed(repository: Path, **kwargs: object) -> dict[str, object]:
        nonlocal calls
        calls += 1
        result = original(repository, sites=("BOKE",))
        if calls == 3:
            result["sites"]["BOKE"]["full_pollen_N"] += 1
        return result

    monkeypatch.setattr(sample_weighting, "read_contributions", changed)
    output = tmp_path / "changed"
    with pytest.raises(ValueError, match="changed during grain resampling"):
        sample_weighting.run(Path(selected), output, grain_resampling=True)
    assert not (output / "result.json").exists()
