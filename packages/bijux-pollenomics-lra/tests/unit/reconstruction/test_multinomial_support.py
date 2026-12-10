"""Preserve the effective support of pollen multinomial draws."""

from __future__ import annotations

from contextlib import nullcontext
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.draws import multidraw, rmultinom_reveals


@pytest.mark.parametrize(
    "values",
    [[675.0, 1e-15], [675.0, 1e-15, 0.0], [0.0, 675.0, 1e-15], [1e-15, 675.0, 1e-15]],
)
@pytest.mark.parametrize("regional", [False, True])
def test_refuse_lost_effective_support_before_rng(
    values: list[float], regional: bool
) -> None:
    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    with pytest.raises(ValidationError, match="support is lost"):
        if regional:
            rmultinom_reveals(3, values, rng=generator)
        else:
            multidraw(values, rng=generator)
    assert generator.random() == control.random()


@pytest.mark.parametrize("values", [[1e-15, 675.0], [20.0, 30.0, 50.0], [675.0, 0.0]])
@pytest.mark.parametrize("regional", [False, True])
def test_admitted_draws_preserve_numpy_seeded_sequence(
    values: list[float], regional: bool
) -> None:
    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    total = float(np.sum(values))
    probabilities = np.asarray(values) / total
    expected: np.ndarray
    if regional:
        expected = (
            100 * control.multinomial(int(total), probabilities, size=3).T / total
        )
        actual = rmultinom_reveals(3, values, rng=generator)
    else:
        expected = control.multinomial(int(total), probabilities)
        actual = multidraw(values, rng=generator)
    np.testing.assert_array_equal(actual, expected)
    assert generator.random() == control.random()


def test_reveals_refuses_effective_support_loss_before_ppe_sampling() -> None:
    import pandas as pd

    from bijux_pollenomics_lra.reconstruction.regional import REVEALS

    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    parameters = pd.DataFrame({"ppe": [1.0, 1.0], "ppe.error": [0.1, 0.1]})
    with pytest.raises(ValidationError, match="support is lost"):
        REVEALS(
            [0.0, 675.0, 1e-15], 2, parameters, deposition=[1.0, 1.0], rng=generator
        )
    assert generator.random() == control.random()


def test_analytical_love_refuses_effective_support_loss_before_ppe_sampling() -> None:
    import pandas as pd

    from bijux_pollenomics_lra.reconstruction.analytical import lov

    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    pollen = pd.DataFrame({"age": [0], "A": [675.0], "B": [1e-15]})
    parameters = {
        "ppes": pd.DataFrame(
            {
                "Taxon": ["A", "B"],
                "fallspeed": [0.03, 0.04],
                "ppe": [1.0, 1.0],
                "ppe.error": [0.1, 0.1],
            }
        ),
        "error": True,
    }
    with pytest.raises(ValidationError, match="support is lost"):
        lov(pollen, [0.1, 0.1], parameters, rng=generator)
    assert generator.random() == control.random()


@pytest.mark.parametrize("optimized", [False, True])
def test_love_wrappers_refuse_effective_support_loss_before_rng(
    optimized: bool,
) -> None:
    from bijux_pollenomics_lra.reconstruction.analytical import LOVEr
    from bijux_pollenomics_lra.reconstruction.optimized import LOVEoptim
    from bijux_pollenomics_lra.resources.examples import load_love_example

    local, regional, parameters, rings = load_love_example()
    local.iloc[0, 1:] = [675.0, 1e-15, *([0.0] * (len(local.columns) - 3))]
    parameters = dict(parameters)
    parameters["error"] = True
    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    warning = (
        pytest.warns(UserWarning, match="Terrestrial area")
        if optimized
        else nullcontext()
    )
    with warning, pytest.raises(ValidationError, match="support is lost"):
        function = LOVEoptim if optimized else LOVEr
        function(
            local,
            regional,
            parameters,
            rings,
            10,
            repeats=1,
            stochastic=True,
            rng=generator,
            regional_cover_draws=np.full((1, len(local.columns) - 1), 0.1),
        )
    assert generator.random() == control.random()


@pytest.mark.parametrize("mode", ["supplied", "callback", "deterministic"])
def test_reveals_alternative_draw_paths_do_not_use_default_multinomial(
    mode: str,
) -> None:
    import pandas as pd

    from bijux_pollenomics_lra.reconstruction.regional import REVEALS

    parameters = pd.DataFrame({"ppe": [1.0, 1.0], "ppe.error": [0.0, 0.0]})
    options: dict[str, Any] = {"ppe_draws": np.ones((1, 2)), "return_samples": True}
    if mode == "supplied":
        options["pollen_draws"] = np.array([[100.0, 0.0]])
    elif mode == "callback":
        options["pollenfun"] = lambda **_: np.array([100.0, 0.0])
    else:
        options["stochastic"] = False
    result = REVEALS(
        [0.0, 675.0, 1e-15], 1, parameters, deposition=[1.0, 1.0], **options
    )
    assert result["samples"].shape == (1, 2)
