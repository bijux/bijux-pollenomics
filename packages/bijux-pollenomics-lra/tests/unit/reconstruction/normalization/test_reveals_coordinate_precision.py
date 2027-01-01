"""Protect the sample coordinate returned by the REVEALS wrappers."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import RevealsConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.regional import (
    REVEALS,
    REVEALSinR,
    checkREVEALS,
)
from bijux_pollenomics_lra.workflows.regional import run_reveals


def _pollen(coordinates: list[object]) -> pd.DataFrame:
    return pd.DataFrame(
        {"depth": coordinates, "A": [1] * len(coordinates), "B": [1] * len(coordinates)}
    )


def _params() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "species": ["A", "B"],
            "fallspeed": [0.03, 0.03],
            "ppe": [1, 1],
            "ppe.error": [0, 0],
        }
    )


@pytest.mark.parametrize(
    "coordinate",
    [Decimal("1e-400"), Decimal("-1e-400"), Fraction(1, 10**400), "1e-400", b"-1e-400"],
)
@pytest.mark.parametrize("route", ["check", "wrapper", "workflow"])
def test_wrapper_refuses_detectable_coordinate_underflow(
    coordinate: object, route: str
) -> None:
    pollen = _pollen([coordinate])
    with pytest.raises(ValidationError, match="coordinate"):
        if route == "check":
            checkREVEALS(pollen, _params(), "lake", 100, "lsm unstable", 1, 1000)
        elif route == "wrapper":
            REVEALSinR(
                pollen,
                _params(),
                "lake",
                100,
                n=1,
                regionCutoff=1000,
                stochastic=False,
                verbose=False,
            )
        else:
            run_reveals(
                pollen,
                _params(),
                RevealsConfig(
                    "lake", 100, iterations=1, region_cutoff_m=1000, stochastic=False
                ),
            )
    assert pollen.iloc[0, 0] == coordinate


@pytest.mark.parametrize(
    "coordinate,expected",
    [(Decimal("0"), 0.0), (Decimal("5e-324"), 5e-324), (Decimal("-0.25"), -0.25)],
)
def test_wrapper_retains_representable_coordinate(
    coordinate: Decimal, expected: float
) -> None:
    result = REVEALSinR(
        _pollen([coordinate]),
        _params(),
        "lake",
        100,
        n=1,
        regionCutoff=1000,
        stochastic=False,
        verbose=False,
    )
    assert result["depth"].iloc[0] == expected


def test_snapshot_workflow_refuses_detectable_text_coordinate_underflow() -> None:
    with pytest.raises(ValidationError, match="coordinate"):
        run_reveals(
            _pollen(["1e-400"]),
            _params(),
            RevealsConfig(
                "lake", 100, iterations=1, region_cutoff_m=1000, stochastic=False
            ),
            input_ownership="snapshot",
        )


def test_coordinate_refusal_precedes_draw_callbacks() -> None:
    calls: list[str] = []

    def callback(*args: Any, **kwargs: Any) -> Any:
        calls.append("draw")
        return [1, 1]

    with pytest.raises(ValidationError, match="coordinate"):
        REVEALSinR(
            _pollen([Decimal("1e-400")]),
            _params(),
            "lake",
            100,
            n=1,
            regionCutoff=1000,
            ppefun=callback,
            pollenfun=callback,
            verbose=False,
        )
    assert calls == []


def test_wrapper_does_not_repeat_opaque_coordinate_conversion() -> None:
    class Opaque:
        def __init__(self) -> None:
            self.calls = 0

        def __float__(self) -> float:
            self.calls += 1
            return 1.0

    value = Opaque()
    with pytest.raises(ValidationError, match="numeric"):
        checkREVEALS(_pollen([value]), _params(), "lake", 100, "lsm unstable", 1, 1000)
    assert value.calls == 1


@pytest.mark.parametrize("opaque_first", [False, True])
def test_detectable_coordinate_refusal_with_an_opaque_neighbor(
    opaque_first: bool,
) -> None:
    class Opaque:
        def __init__(self) -> None:
            self.calls = 0

        def __float__(self) -> float:
            self.calls += 1
            return 1.0

    value = Opaque()
    coordinates = (
        [value, Decimal("1e-400")] if opaque_first else [Decimal("1e-400"), value]
    )
    with pytest.raises(ValidationError, match="coordinate"):
        checkREVEALS(
            _pollen(coordinates), _params(), "lake", 100, "lsm unstable", 1, 1000
        )
    assert value.calls == 1


def test_extended_precision_coordinate_lost_to_zero_is_refused() -> None:
    with np.errstate(under="ignore"):
        value = np.longdouble("1e-400")
    if value == 0:
        pytest.skip("platform longdouble cannot represent the source value")
    pollen = _pollen([0, 0])
    pollen["depth"] = pd.Series([np.longdouble(0), value], dtype=object)
    assert pollen["depth"].iloc[0] == 0
    assert pollen["depth"].iloc[1] != 0
    with pytest.raises(ValidationError, match="coordinate"):
        checkREVEALS(pollen, _params(), "lake", 100, "lsm unstable", 1, 1000)


def test_lower_level_reveals_does_not_return_the_coordinate() -> None:
    result = REVEALS(
        [Decimal("1e-400"), 1, 1],
        n=1,
        ppes=[[1, 0], [1, 0]],
        deposition=[1, 1],
        stochastic=False,
        return_samples=True,
    )
    assert result["samples"].tolist() == [[50.0, 50.0]]
