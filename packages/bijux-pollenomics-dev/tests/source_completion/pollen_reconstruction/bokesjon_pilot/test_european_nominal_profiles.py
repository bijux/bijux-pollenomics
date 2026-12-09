"""European profiles keep source versions, missingness and native support distinct."""

from decimal import Decimal, localcontext
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    european_nominal_profiles as profiles,
)


def repository() -> Path:
    path = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if path is None:
        pytest.skip("public source checkout was not selected")
    return Path(path)


def test_compiled_profiles_preserve_version_and_missing_ulmus() -> None:
    payload = (repository() / profiles.EUROPE).read_bytes()
    first = profiles.select_profile(payload, "v1", ["Betula", "Quercus"])
    second = profiles.select_profile(payload, "v2", ["Betula", "Quercus"])
    assert [r["rpp"] for r in first] == pytest.approx([5.6725, 4.8842857])
    assert [r["rpp"] for r in second] == pytest.approx([4.94, 2.924])
    assert all(r["uncertainty_kind"] == "compiled_mean_standard_error" for r in second)
    poaceae = profiles.select_profile(payload, "v2", ["Poaceae"])[0]
    assert poaceae["rpp"] == 1
    assert poaceae["reported_standard_error"] is None
    with pytest.raises(ValueError, match="missing"):
        profiles.select_profile(payload, "v2", ["Betula", "Ulmus"])
    with pytest.raises(ValueError, match="version"):
        profiles.select_profile(payload, "v3", ["Betula"])
    with pytest.raises(ValueError, match="unique"):
        profiles.select_profile(payload, "v2", ["Betula", "Betula"])
    with pytest.raises(ValueError, match="identity"):
        profiles.select_profile(payload + b"\n", "v2", ["Betula"])


def test_public_bokesjon_panel_uses_actual_reveals() -> None:
    result = profiles.compare(repository())
    assert result["source_sample_ids"] == [552419, 552422, 552421]
    assert result["panel_counts"] == [570, 388]
    assert result["profiles"]["v1"]["betula_percent"] == pytest.approx(47.9035718365)
    assert result["profiles"]["v2"]["betula_percent"] == pytest.approx(38.7291364987)
    assert (
        result["profiles"]["v1"]["betula_percent"]
        != result["profiles"]["v2"]["betula_percent"]
    )
    with localcontext() as context:
        context.prec = 50
        for profile in result["profiles"].values():
            weights = [
                Decimal(str(row["rpp"])) * Decimal(str(factor))
                for row, factor in zip(
                    profile["parameters"], profile["deposition_factors"], strict=True
                )
            ]
            b, q = (
                Decimal(count) / weight
                for count, weight in zip([570, 388], weights, strict=True)
            )
            assert profile["betula_percent"] == pytest.approx(float(100 * b / (b + q)))
