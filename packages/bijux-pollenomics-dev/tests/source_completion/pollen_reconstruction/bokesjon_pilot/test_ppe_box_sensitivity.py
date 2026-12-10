"""Conditional PPE corners use the retained source and actual host products."""

from __future__ import annotations

import csv
from fractions import Fraction
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_weighting,
)


def test_source_bound_ppe_corner_products(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[6]
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions,
    )

    original = sample_contributions._pinned_bytes

    def boke_only(path: Path, size: int, digest: str) -> bytes:
        assert path.name != sample_contributions.SOURCES["KRAG"][0]
        return original(path, size, digest)

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", boke_only)
    output = tmp_path / "ppe-box"
    result = sample_weighting.run(root, output, three_taxon_panel=True, ppe_box=True)
    account = result["ppe_box"]
    assert len(account["corners"]) == 8
    assert len({tuple(row["directions"]) for row in account["corners"]}) == 8
    assert account["taxa"] == ["Betula", "Fraxinus", "Ulmus"]
    assert account["counts"] == [570, 94, 105]
    assert json.loads((output / "result.json").read_text()) == result
    with (output / "three-taxon/numerical/deposition_factors.csv").open(
        newline=""
    ) as stream:
        factor_rows = list(csv.DictReader(stream))
    assert [row["index"] for row in factor_rows] == account["taxa"]
    factors = [Fraction.from_float(float(row["K"])) for row in factor_rows]
    all_values = []
    for row in account["corners"]:
        values = [Fraction(value) for value in row["exact_percent"]]
        assert sum(values, Fraction()) == 100
        all_values.append(values)
        ppe = [
            Fraction.from_float(float.fromhex(value)) for value in row["ppe_binary64"]
        ]
        weights = [
            Fraction(count) / (p * k)
            for count, p, k in zip(account["counts"], ppe, factors, strict=True)
        ]
        assert values == [100 * weight / sum(weights, Fraction()) for weight in weights]
        assert (output / row["product"] / "manifest.json").is_file()
    for index, taxon in enumerate(account["taxa"]):
        observed = [row[index] for row in all_values]
        reported = account["corner_ranges"][index]
        assert reported["taxon"] == taxon
        assert Fraction(reported["minimum"]) == min(observed)
        assert Fraction(reported["maximum"]) == max(observed)
    assert float(Fraction(account["corner_ranges"][0]["minimum"])) == pytest.approx(
        34.7537253925
    )
    assert float(Fraction(account["corner_ranges"][0]["maximum"])) == pytest.approx(
        39.5021084552
    )


def test_ppe_box_requires_three_taxon_panel(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[6]
    with pytest.raises(ValueError, match="three-taxon panel"):
        sample_weighting.run(root, tmp_path / "no-panel", ppe_box=True)


@pytest.mark.parametrize(
    "mutation", ["axis", "boolean", "negative_sd", "zero_lower", "overflow"]
)
def test_invalid_source_ppe_profile_refuses(mutation: str) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        ppe_box,
    )

    base = {
        "parameters": [
            {"taxon": taxon, "ppe": ppe, "ppe_sd": sd}
            for taxon, ppe, sd in [
                ("Betula", 5.106, 0.303),
                ("Fraxinus", 1.044, 0.048),
                ("Ulmus", 1.27, 0.05),
            ]
        ]
    }
    if mutation == "axis":
        base["parameters"].reverse()
    elif mutation == "boolean":
        base["parameters"][0]["ppe"] = True
    elif mutation == "negative_sd":
        base["parameters"][0]["ppe_sd"] = -1
    elif mutation == "zero_lower":
        base["parameters"][0]["ppe_sd"] = 5.106
    else:
        base["parameters"][0]["ppe"] = 1e308
        base["parameters"][0]["ppe_sd"] = 1e308 * 0.9
    with pytest.raises(ValueError, match="PPE sensitivity"):
        ppe_box.corner_profiles(base)


@pytest.mark.parametrize(
    "mutation", ["axis", "ppe", "ppe_sd", "fall_speed", "corner", "baseline", "pooled"]
)
def test_changed_scenario_or_earlier_product_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    from bijux_pollenomics.analysis.lra.api import LRARefusal
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        ancient_three_taxon,
    )

    root = Path(__file__).resolve().parents[6]
    output = tmp_path / "changed"
    original = ancient_three_taxon.compute
    calls = 0

    def changed(
        repository: Path,
        destination: Path,
        base: dict[str, Any],
        samples: list[dict[str, Any]],
        native: list[list[int]],
        checker: Path | None = None,
    ) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        if calls == 2 and mutation == "axis":
            base["parameters"].reverse()
        if calls == 2 and mutation == "ppe":
            base["parameters"][0]["ppe"] += 0.1
        if calls == 2 and mutation == "ppe_sd":
            base["parameters"][0]["ppe_sd"] += 0.01
        if calls == 2 and mutation == "fall_speed":
            base["parameters"][0]["fallspeed_m_s"] += 0.001
        result = original(
            repository, destination, base, samples, native, checker=checker
        )
        if calls == 9 and mutation in {"corner", "baseline", "pooled"}:
            relative = {
                "corner": "ppe-corners/minus-minus-minus",
                "baseline": "three-taxon",
                "pooled": "pooled",
            }[mutation]
            target = output / relative / "numerical/reconstruction.csv"
            target.write_bytes(target.read_bytes() + b"\n")
        return result

    monkeypatch.setattr(ancient_three_taxon, "compute", changed)
    with pytest.raises((ValueError, LRARefusal)):
        sample_weighting.run(root, output, three_taxon_panel=True, ppe_box=True)
    assert not (output / "result.json").exists()


def test_source_change_after_corners_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        ancient_three_taxon,
    )

    root = Path(__file__).resolve().parents[6]
    output = tmp_path / "changed-source"
    original = ancient_three_taxon.native_panel
    calls = 0

    def changed(repository: Path) -> list[list[int]]:
        nonlocal calls
        calls += 1
        value = original(repository)
        if calls == 3:
            value[0][1] += 1
        return value

    monkeypatch.setattr(ancient_three_taxon, "native_panel", changed)
    with pytest.raises(ValueError, match="Source support or request changed"):
        sample_weighting.run(root, output, three_taxon_panel=True, ppe_box=True)
    assert not (output / "result.json").exists()
