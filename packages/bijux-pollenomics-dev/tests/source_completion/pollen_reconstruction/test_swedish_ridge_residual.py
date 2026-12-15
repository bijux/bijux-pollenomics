"""Check exact represented ridge residuals and source-bound fit identity."""

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_ridge import (
    represented,
    source,
)

ROOT = Path(__file__).resolve().parents[5]


def checker(value: str | None) -> Path:
    if not value:
        pytest.skip("Compiled ridge residual checker was not selected")
    return Path(value)


def run(
    binary: Path, claims: list[dict[str, Any]]
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(binary)],
        input=json.dumps(claims).encode(),
        capture_output=True,
        check=False,
        timeout=30,
    )


def test_ridge_residual_protocol() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_RIDGE_RESIDUAL_CHECKER"))
    claim = {
        "margin": 1,
        "coupling": 1,
        "scale": 1,
        "beta0": 1,
        "beta1": 3,
        "solution0": 2,
        "solution1": 3,
        "rhs0": 1,
        "rhs1": 4,
        "maximum": 2,
    }
    accepted = run(binary, [claim])
    assert (accepted.returncode, accepted.stdout) == (0, b"ridge-residual-accepted\n")
    for changed in (
        {**claim, "margin": 0},
        {**claim, "coupling": -1},
        {**claim, "scale": 0},
        {**claim, "solution0": 3},
        {**claim, "rhs1": 5},
        {**claim, "maximum": 1},
    ):
        result = run(binary, [changed])
        assert (result.returncode, result.stdout) == (1, b"rejected\n")
    assert run(binary, []).returncode == 1


def test_replayed_swedish_fit() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_RIDGE_RESIDUAL_CHECKER"))
    result = source.source_report(ROOT, binary)
    assert result["target_dataset_id"] == "53995"
    assert result["bin_id"] == -1
    assert result["training_dataset_ids"] == ["19913", "54001"]
    assert result["coefficient_axes"] == len(result["taxa"]) == 16
    assert (
        0 <= Fraction(result["maximum_coefficient_error_bound"]) < Fraction(1, 10**10)
    )
    assert result["historical_status"] == "refused_different_fit_and_scale_provenance"
    assert result["model_sha256"] != result["historical_model_sha256"]
    weights = [
        Fraction.from_float(float.fromhex(value))
        for value in result["target_feature_offsets_hex"]
    ]
    linear_bound = Fraction(result["maximum_exact_linear_predictor_error_bound"])
    assert len(result["certificates"]) == 16
    for row in result["certificates"]:
        claim = row["claim"]
        exact_error = sum(
            (
                weights[i]
                * Fraction(claim[f"solution{i}"] - claim[f"beta{i}"], claim["scale"])
                for i in range(2)
            ),
            Fraction(),
        )
        assert abs(exact_error) <= linear_bound
    assert "nonlinear prediction error" in result["scope"]


def test_exact_host_encoding_and_incompatible_matrices() -> None:
    import numpy as np

    design = np.array([[1.0, -1.0], [-1.0, 1.0]])
    response = np.array([[1.0], [-1.0]])
    beta = np.array([[0.0], [0.0]])
    claims, bound, matrix_scale = represented.encode_system(design, response, beta, 1.0)
    claim = claims[0]
    assert matrix_scale == 1
    assert claim["margin"] == 1 and claim["coupling"] == 2
    assert Fraction(claim["solution0"], claim["scale"]) == Fraction(2, 5)
    assert Fraction(claim["solution1"], claim["scale"]) == Fraction(-2, 5)
    assert bound == Fraction(2, 1)
    with pytest.raises(ValueError, match="axes"):
        represented.encode_system(design, np.array([]), beta, 1.0)
    with pytest.raises(ValueError, match="symmetric"):
        represented.encode_system(
            np.array([[1.0, 0.0], [0.0, 2.0]]), response, beta, 1.0
        )
    with pytest.raises(ValueError, match="symmetric"):
        represented.encode_system(design, response, beta, 0.0)


def test_changed_source_pin_refuses_before_fit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(source.SOURCE_HASHES, "config.json", "0" * 64)
    with pytest.raises(ValueError, match="Pinned source differs"):
        source.source_report(ROOT, Path("unused"))
