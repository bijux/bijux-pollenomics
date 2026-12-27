"""Live native-R observations, separate from stored-profile provenance."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import numpy as np
import pytest

from bijux_pollenomics_lra.dispersal.kernels import gpm_values
from bijux_pollenomics_lra.dispersal.loess import Loess1D
from bijux_pollenomics_lra.models.errors import ValidationError


@pytest.mark.parametrize(
    "case", ["constant", "linear", "sparse", "deficient", "default", "gpm", "1overd"]
)
def test_live_reference_preserves_warnings_and_supported_values(
    case: str, tmp_path: Path
) -> None:
    executable = shutil.which("Rscript")
    if executable is None:
        pytest.skip("Native-R observation requires an explicitly available Rscript")
    x = np.arange(10, dtype=float)
    y = np.ones(10)
    queries = np.array([0, 0.25, 4.5, 8.5, 9])
    span = 0.5
    if case == "linear":
        y = 2 * x + 1
    elif case == "sparse":
        x = np.arange(4, dtype=float)
        y = 1 + 2 * x + x**2
        queries = np.linspace(0, 3, 13)
        span = 1
    elif case in {"deficient", "default"}:
        span = 0.3 if case == "deficient" else 0.015
    elif case == "gpm":
        x = np.linspace(0, 100, 1001) ** 3
        y = np.asarray(gpm_values(x, 0.03, 0.12, 0.25, 3))
        queries = np.array([0, 100, 100_000])
        span = 0.015
    elif case == "1overd":
        x = (1 + np.arange(661) * 0.15) ** 3
        y = 1 / x
        y /= y.sum()
        queries = np.array([1, 100, 100_000])
        span = 0.015
    data, targets = tmp_path / "inputs.csv", tmp_path / "queries.txt"
    np.savetxt(data, np.column_stack((x, y)), delimiter=",", fmt="%.17g")
    np.savetxt(targets, queries, fmt="%.17g")
    result = subprocess.run(
        [
            executable,
            "--vanilla",
            str(Path(__file__).with_name("native.R")),
            str(data),
            str(targets),
            str(span),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    rows = [line.split("\t", 1) for line in result.stdout.splitlines()]
    assert rows[0][0] == "version"
    print(f"native case={case}\n{result.stdout}", end="")
    observations = [value for tag, value in rows if tag == "prediction"]
    if case in {"deficient", "default"}:
        assert any(tag in {"warning", "error"} for tag, _ in rows)
        with pytest.raises(ValidationError, match="positive-weight"):
            Loess1D.fit(x, y, span=span)
    else:
        warnings = [value for tag, value in rows if tag == "warning"]
        assert not any(tag == "error" for tag, _ in rows)
        actual = Loess1D.fit(x, y, span=span)(queries)
        native = np.array(observations, dtype=float)
        if case in {"gpm", "1overd"}:
            # Measure existing kernel differences without certifying translation
            # parity. Separate before/after controls protect the admitted fit.
            assert native.shape == queries.shape
            assert np.isfinite(native).all()
            assert all("k-d tree limited by memory" in value for value in warnings)
            print(
                f"kernel_native_max_abs_difference={np.max(np.abs(actual - native)):.17g}"
            )
            return
        assert not warnings
        np.testing.assert_allclose(
            actual,
            native,
            rtol=0,
            atol=3e-13,
        )
