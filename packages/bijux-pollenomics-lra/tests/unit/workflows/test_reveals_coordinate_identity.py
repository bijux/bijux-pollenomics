"""Preserve sample identities at the regional wrapper's binary64 boundary."""

import csv
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import RevealsConfig, ValidationError, run_reveals
from bijux_pollenomics_lra.reconstruction.regional import REVEALSinR, checkREVEALS


def _inputs(values: list[object]) -> tuple[pd.DataFrame, pd.DataFrame]:
    pollen = pd.DataFrame(
        {"coordinate": pd.Series(values, dtype=object), "A": [1, 2], "B": [2, 1]}
    )
    params = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.02],
        }
    )
    return pollen, params


@pytest.mark.parametrize(
    "values",
    [
        [2**53, 2**53 + 1],
        [Decimal("0.1"), Decimal("0.10000000000000001")],
        ["0.1", "0.10000000000000001"],
        ["0.1", 0.1],
    ],
)
def test_coordinate_precision_loss_refused_before_public_calculations(
    values: list[object],
) -> None:
    pollen, params = _inputs(values)
    for call in (
        lambda: checkREVEALS(pollen, params, "lake", 300, "lsm unstable", 2, 100_000),
        lambda: REVEALSinR(
            pollen, params, "lake", 300, n=2, verbose=False, stochastic=False
        ),
        lambda: run_reveals(
            pollen, params, RevealsConfig("lake", 300, iterations=2, stochastic=False)
        ),
    ):
        with pytest.raises(ValidationError) as error:
            call()
        assert error.value.reason_code == "coordinate_precision_loss"


def test_ordinary_and_duplicate_coordinates_keep_result_and_csv(tmp_path: Path) -> None:
    pollen, params = _inputs([0.1, 0.2])
    config = RevealsConfig("lake", 300, iterations=2, stochastic=False)
    workflow = run_reveals(pollen, params, config)
    wrapper = REVEALSinR(
        pollen, params, "lake", 300, n=2, verbose=False, stochastic=False
    )
    pd.testing.assert_frame_equal(workflow.table, wrapper)
    destination = workflow.write(tmp_path / "result")
    with (destination / "reconstruction.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert [float(row["coordinate"]) for row in rows] == [0.1, 0.2]
    duplicate, params = _inputs([0.1, 0.1])
    assert run_reveals(duplicate, params, config).table["coordinate"].tolist() == [
        0.1,
        0.1,
    ]


def test_large_exact_integers_remain_distinct() -> None:
    pollen, params = _inputs([2**53, 2**53 + 2])
    result = run_reveals(
        pollen, params, RevealsConfig("lake", 300, iterations=2, stochastic=False)
    )
    assert result.table["coordinate"].tolist() == [float(2**53), float(2**53 + 2)]


def test_decimal_subclass_cannot_hide_a_collision() -> None:
    class DecimalSubclass(Decimal):
        def __float__(self) -> float:
            raise AssertionError("subclass conversion must not run")

    pollen, params = _inputs(
        [DecimalSubclass("0.1"), DecimalSubclass("0.10000000000000001")]
    )
    for call in (
        lambda: REVEALSinR(
            pollen, params, "lake", 300, n=2, verbose=False, stochastic=False
        ),
        lambda: run_reveals(
            pollen, params, RevealsConfig("lake", 300, iterations=2, stochastic=False)
        ),
    ):
        with pytest.raises(ValidationError, match="coordinate type"):
            call()


@pytest.mark.parametrize(
    "values",
    [
        [np.float64(0.1), np.float64(0.2)],
        [np.str_("0.1"), np.str_("0.2")],
        [np.bytes_(b"0.1"), np.bytes_(b"0.2")],
    ],
)
def test_native_numpy_coordinates_remain_admitted(values: list[object]) -> None:
    pollen, params = _inputs(values)
    result = run_reveals(
        pollen, params, RevealsConfig("lake", 300, iterations=2, stochastic=False)
    )
    assert result.table["coordinate"].tolist() == [0.1, 0.2]
