"""Check conditional marginal screens against exact pinned LandClim tokens."""

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.essd_reproduction import pft_crosswalk as source
from bijux_pollenomics_dev.essd_reproduction.pft_covariance.bounded_population import (
    _screen_tokens,
    screen_pinned_source,
)


def test_checked_pinned_population_screen(tmp_path: Path) -> None:
    """Retain source ownership and explicitly refuse invalid model assumptions."""
    selected = os.environ.get("BIJUX_LRA_BOUNDED_POPULATION_CHECKER")
    if not selected:
        pytest.skip("Compiled bounded population checker was not selected")
    checker = Path(selected)
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    result = screen_pinned_source(
        root,
        window=12,
        grid_id="49030",
        column="Quercus.deciduous",
        interpret_as_population_sd=True,
        checker=checker,
    )
    mean, sd = Fraction(result.mean_token), Fraction(result.uncertainty_token)
    if (
        result.archive_sha256 != source.PINNED[source.ARCHIVE]
        or (result.window, result.grid_id, result.column)
        != (12, "49030", "Quercus.deciduous")
        or not sd * sd > mean * (100 - mean)
        or result.conclusion != "inequality_violation"
    ):
        pytest.fail(
            "Pinned source account did not satisfy its conditional control",
            pytrace=False,
        )
    assert _screen_tokens("50", "50", checker) == "inconclusive"
    # For the same two endpoint draws, sample variance uses n - 1, not n.
    population_variance = (Fraction(50) ** 2 + Fraction(50) ** 2) / 2
    sample_variance = (Fraction(50) ** 2 + Fraction(50) ** 2) / 1
    assert population_variance == 2500
    assert sample_variance == 5000
    assert _screen_tokens("0", "0", checker) == "inconclusive"
    assert _screen_tokens("100", "0", checker) == "inconclusive"
    assert (
        _screen_tokens("50", "50.00000000000000000001", checker)
        == "inequality_violation"
    )
    for bad_mean, bad_sd in (
        ("#N/A", "0"),
        ("0", "NaN"),
        ("-1", "0"),
        ("0", "-1"),
        ("101", "0"),
        ("", "0"),
    ):
        with pytest.raises(ValueError):
            _screen_tokens(bad_mean, bad_sd, checker)
    for params in (
        {
            "window": True,
            "grid_id": "49030",
            "column": "ST",
            "interpret_as_population_sd": True,
        },
        {
            "window": 12,
            "grid_id": "not-a-grid",
            "column": "ST",
            "interpret_as_population_sd": True,
        },
        {
            "window": 12,
            "grid_id": "49030",
            "column": "not-a-column",
            "interpret_as_population_sd": True,
        },
        {
            "window": 12,
            "grid_id": "49030",
            "column": "ST",
            "interpret_as_population_sd": False,
        },
    ):
        with pytest.raises(ValueError):
            screen_pinned_source(root, checker=checker, **params)  # type: ignore[arg-type]
    changed = tmp_path / source.ARCHIVE
    changed.parent.mkdir(parents=True)
    changed.write_bytes(b"changed source")
    with pytest.raises(ValueError, match="archive differs"):
        screen_pinned_source(
            tmp_path,
            window=12,
            grid_id="49030",
            column="ST",
            interpret_as_population_sd=True,
            checker=checker,
        )
    base = {"mean": 50, "sd": 50, "scale": 1}
    for request in ({**base, "scale": 0}, {**base, "sd": -1}, {"mean": 50, "sd": 50}):
        result_raw = subprocess.run(
            [str(checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            check=False,
        )
        assert result_raw.returncode != 0
