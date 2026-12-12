"""REVEALS must not silently coerce a nonzero native pollen value to zero."""

from decimal import Decimal
from fractions import Fraction
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import RevealsConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.reconstruction.regional import (
    REVEALS,
    REVEALSinR,
    reveals_cover,
)
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.regional import run_reveals


@pytest.mark.parametrize(
    "value", ["1e-400", "-1e-400", Decimal("1e-400"), Fraction(-1, 10**400)]
)
def test_reveals_cover_refuses_pollen_lost_during_coercion(value: object) -> None:
    with pytest.raises(ValidationError, match="nonzero.*rounded to zero"):
        reveals_cover([value, 1], [1, 1], [1, 1], round_digits=None)


@pytest.mark.parametrize("value", ["1e-400", "-1e-400", Decimal("1e-400")])
@pytest.mark.parametrize("source", ["input", "draw", "callback"])
def test_reveals_refuses_lossy_pollen_in_each_supported_path(
    value: object, source: str
) -> None:
    arguments: dict[str, Any] = {
        "n": 1,
        "ppes": [[1, 0], [1, 0]],
        "deposition": [1, 1],
        "stochastic": False,
    }
    pollen: list[object] = [1, 1, 1]
    if source == "input":
        pollen[1] = value
    elif source == "draw":
        arguments["pollen_draws"] = [[value, 1]]
    else:
        arguments["pollenfun"] = lambda **_kwargs: [value, 1]
    with pytest.raises(ValidationError, match="nonzero.*rounded to zero"):
        REVEALS(pollen, **arguments)


@pytest.mark.parametrize("value", [0, -0.0, "0e-400", Decimal("0"), "1e-323"])
def test_reveals_preserves_true_zero_and_representable_subnormal(value: object) -> None:
    cover = reveals_cover([value, 1], [1, 1], [1, 1], round_digits=None)
    assert np.isfinite(cover).all()
    if value == "1e-323":
        assert cover[0] > 0
    else:
        assert cover[0] == 0


def test_reveals_does_not_apply_count_rule_to_coordinate() -> None:
    result = REVEALS(
        ["1e-400", 1, 1],
        n=1,
        ppes=[[1, 0], [1, 0]],
        deposition=[1, 1],
        stochastic=False,
    )
    np.testing.assert_allclose(result["meansim"], [50, 50])


def test_source_wrapper_refuses_lossy_pollen_before_model_execution() -> None:
    pollen = pd.DataFrame({"depth": [1], "first": ["-1e-400"], "second": [1]})
    params = pd.DataFrame(
        {"fallspeed": [0.05, 0.05], "ppe": [1, 1], "ppe.error": [0, 0]},
        index=pd.Index(["first", "second"], name="taxon"),
    )
    with pytest.raises(ValidationError, match="nonzero.*rounded to zero"):
        REVEALSinR(pollen, params, "lake", 600, n=1, stochastic=False)


def test_numpy_object_input_preserves_decimal_origin() -> None:
    pollen = np.array([Decimal("1e-400"), 1], dtype=object)
    with pytest.raises(ValidationError, match="nonzero.*rounded to zero"):
        reveals_cover(pollen, [1, 1], [1, 1], round_digits=None)


@pytest.mark.parametrize("value", [np.str_("1e-400"), np.bytes_(b"-1e-400")])
def test_numpy_text_scalars_preserve_source_precision(value: object) -> None:
    pollen = np.array([value, 1], dtype=object)
    with pytest.raises(ValidationError, match="nonzero.*rounded to zero"):
        reveals_cover(pollen, [1, 1], [1, 1], round_digits=None)


def test_opaque_numeric_object_is_not_converted_twice() -> None:
    class OpaqueZero:
        calls = 0

        def __float__(self) -> float:
            self.calls += 1
            return 0.0

    value = OpaqueZero()
    pollen = np.array([value, 1], dtype=object)
    result = reveals_cover(pollen, [1, 1], [1, 1], round_digits=None)
    assert value.calls == 1
    np.testing.assert_array_equal(result, [0, 100])


def test_lossy_known_value_is_refused_even_with_opaque_neighbor() -> None:
    class OpaqueOne:
        calls = 0

        def __float__(self) -> float:
            self.calls += 1
            return 1.0

    value = OpaqueOne()
    pollen = np.array(["-1e-400", value], dtype=object)
    with pytest.raises(ValidationError, match="nonzero.*rounded to zero"):
        reveals_cover(pollen, [1, 1], [1, 1], round_digits=None)
    assert value.calls == 1


@pytest.mark.parametrize("opaque_first", [True, False])
def test_opaque_row_does_not_hide_known_underflow(opaque_first: bool) -> None:
    class OpaqueRow(list[int]):
        pass

    ordinary = ["1e-400", 1]
    opaque = OpaqueRow([1, 1])
    draws = [opaque, ordinary] if opaque_first else [ordinary, opaque]
    with pytest.raises(ValidationError, match="nonzero.*rounded to zero"):
        REVEALS(
            [1, 1, 1],
            n=2,
            ppes=[[1, 0], [1, 0]],
            deposition=[1, 1],
            stochastic=False,
            pollen_draws=draws,
        )


def test_opaque_row_with_true_zero_keeps_existing_behavior() -> None:
    class OpaqueRow(list[int]):
        pass

    result = REVEALS(
        [1, 1, 1],
        n=2,
        ppes=[[1, 0], [1, 0]],
        deposition=[1, 1],
        stochastic=False,
        return_samples=True,
        pollen_draws=[OpaqueRow([1, 1]), [0, 1]],
    )
    np.testing.assert_array_equal(result["samples"], [[50, 50], [0, 100]])


def test_extended_draw_precision_is_preserved_in_reveals_identity() -> None:
    first = np.longdouble(10)
    second = np.nextafter(first, np.longdouble(11), dtype=np.longdouble)
    assert first != second
    if np.finfo(np.longdouble).eps < np.finfo(np.float64).eps:
        assert float(first) == float(second)
    _, pollen, inputs, _ = load_love_example()
    config = RevealsConfig("lake", 300, iterations=1, stochastic=False)
    digests = []
    for value in (first, second):
        draws = np.full((1, 1, pollen.shape[1] - 1), value, dtype=np.longdouble)
        result = run_reveals(pollen, inputs["ppes"], config, ppe_draws=draws)
        assert result.manifest.inputs["ppe_draws"] == sha256_object(draws)
        digests.append(result.manifest.inputs["ppe_draws"])
    assert digests[0] != digests[1]
