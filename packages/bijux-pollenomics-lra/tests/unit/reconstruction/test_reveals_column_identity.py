"""REVEALS output headers retain one unambiguous owner per column."""

from pathlib import Path

import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import RevealsConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction import regional
from bijux_pollenomics_lra.workflows.regional import run_reveals


def inputs(coordinate: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    pollen = pd.DataFrame({coordinate: [123], "A": [20], "B": [80]})
    params = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.03, 0.03],
        }
    )
    return pollen, params


@pytest.mark.parametrize(
    "coordinate",
    [
        "A.mean",
        "B.median",
        "A.q90",
        "B.q10",
        "A.sd",
        "Distance.weighting",
        "Basin.type",
    ],
)
def test_generated_output_collision_refuses_before_reveals(
    coordinate: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    pollen, params = inputs(coordinate)
    monkeypatch.setattr(
        regional, "REVEALS", lambda *args, **kwargs: pytest.fail("simulation ran")
    )
    with pytest.raises(ValidationError, match="output column labels") as direct:
        regional.checkREVEALS(pollen, params, "lake", 100, "gpm neutral", 2, 100000)
    assert direct.value.reason_code == "ambiguous_reveals_output_columns"
    with pytest.raises(ValidationError, match="output column labels"):
        regional.REVEALSinR(
            pollen,
            params,
            "lake",
            100,
            dwm="gpm neutral",
            n=2,
            verbose=False,
            stochastic=False,
        )
    with pytest.raises(ValidationError, match="output column labels"):
        run_reveals(
            pollen,
            params,
            RevealsConfig(
                "lake",
                100,
                distance_weighting="gpm neutral",
                stochastic=False,
                iterations=2,
            ),
        )


def test_valid_coordinate_survives_public_write_without_duplicate_columns(
    tmp_path: Path,
) -> None:
    pollen, params = inputs("age")
    result = run_reveals(
        pollen,
        params,
        RevealsConfig(
            "lake",
            100,
            distance_weighting="gpm neutral",
            stochastic=False,
            iterations=2,
        ),
    )
    assert result.table.columns.is_unique
    saved = pd.read_csv(result.write(tmp_path / "result") / "reconstruction.csv")
    assert saved.columns.is_unique
    assert saved.loc[0, "age"] == 123
    assert saved.loc[0, "A.mean"] == 20
    assert saved.loc[0, "B.mean"] == 80
