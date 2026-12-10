"""The ancient three-taxon panel retains its native source and host result."""

from __future__ import annotations

import csv
from fractions import Fraction
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.api import LRARefusal
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    ancient_three_taxon,
    sample_contributions,
    sample_weighting,
)


def test_bokesjon_ancient_three_taxon_panel_and_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[6]
    original = sample_contributions._pinned_bytes

    def boke_only(path: Path, size: int, digest: str) -> bytes:
        assert path.name != sample_contributions.SOURCES["KRAG"][0]
        return original(path, size, digest)

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", boke_only)
    output = tmp_path / "comparison"
    result = sample_weighting.run(root, output, three_taxon_panel=True)
    assert json.loads((output / "result.json").read_text()) == result
    panel = result["ancient_three_taxon_panel"]
    assert panel["taxa"] == ["Betula", "Fraxinus", "Ulmus"]
    assert panel["sample_ids"] == [552419, 552422, 552421]
    assert panel["counts"] == [570, 94, 105]
    assert panel["panel_nisp"] == 769
    assert panel["full_pollen_nisp"] == 2553
    assert panel["outside_panel_nisp"] == 1784
    path = output / "three-taxon" / "numerical" / "reconstruction.csv"
    with path.open(newline="") as stream:
        row = next(csv.DictReader(stream))
    assert [float(row[f"{taxon}.mean"]) for taxon in panel["taxa"]] == panel[
        "host_percent"
    ]
    exact = [Fraction(value) for value in panel["exact_percent"]]
    assert sum(exact, Fraction()) == 100
    assert all(
        abs(Fraction.from_float(float(value)) - target)
        <= Fraction(1, 2000) + Fraction(1, 10**10)
        for value, target in zip(panel["host_percent"], exact, strict=True)
    )
    assert "not full vegetation" in panel["scope"]
    assert float(
        Fraction(panel["betula_percent_within_betula_ulmus"])
    ) == pytest.approx(result["pooled_betula_percent"], abs=1e-10)


@pytest.mark.parametrize(
    "change", ["missing", "duplicate", "null", "owner", "reordered"]
)
def test_native_panel_refuses_ambiguous_or_missing_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    owners = [552419, 552422, 552421]
    axis: list[dict[str, Any]] = [
        {
            "native_label": label,
            "taxon_id": taxon_id,
            "cells": [
                {"sample_id": owner, "state": "reported_positive", "count": 1}
                for owner in owners
            ],
        }
        for label, taxon_id in zip(
            ancient_three_taxon.TAXA, ancient_three_taxon.TAXON_IDS, strict=True
        )
    ]
    if change == "missing":
        axis.pop(1)
    elif change == "duplicate":
        axis.append(axis[1])
    elif change == "null":
        axis[1]["cells"][0]["count"] = None
    elif change == "owner":
        axis[1]["cells"][0]["sample_id"] = 1
    else:
        owners = list(reversed(owners))
    monkeypatch.setattr(sample_contributions, "_pinned_bytes", lambda *_args: b"{}")
    monkeypatch.setattr(
        ancient_three_taxon,
        "audit_native_window",
        lambda *_args, **_kwargs: {
            "site_id": 28872,
            "unassignable_age_sample_ids": [],
            "selected_sample_ids": owners,
            "taxon_axis": axis,
        },
    )
    with pytest.raises(ValueError, match="Ancient panel"):
        ancient_three_taxon.native_panel(tmp_path)


def test_ancient_panel_refuses_source_change_before_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[6]
    original = ancient_three_taxon.native_panel
    calls = 0

    def changed(repository: Path) -> list[list[int]]:
        nonlocal calls
        result = original(repository)
        calls += 1
        if calls == 2:
            result[0][1] += 1
        return result

    monkeypatch.setattr(ancient_three_taxon, "native_panel", changed)
    output = tmp_path / "changed"
    with pytest.raises(ValueError, match="Source support or request changed"):
        sample_weighting.run(root, output, three_taxon_panel=True)
    assert not (output / "result.json").exists()


def test_ancient_panel_refuses_wrong_fraxinus_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[6]
    original = ancient_three_taxon.native_panel

    def changed(repository: Path) -> list[list[int]]:
        result = original(repository)
        result[0][1] += 1
        return result

    monkeypatch.setattr(ancient_three_taxon, "native_panel", changed)
    output = tmp_path / "wrong-count"
    with pytest.raises(LRARefusal, match="native counts"):
        sample_weighting.run(root, output, three_taxon_panel=True)
    assert not (output / "result.json").exists()


def test_ancient_panel_refuses_changed_host_product(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[6]
    original = ancient_three_taxon.compute

    def changed(
        repository: Path,
        destination: Path,
        base: dict[str, Any],
        samples: list[dict[str, Any]],
        native: list[list[int]],
    ) -> dict[str, Any]:
        result = original(repository, destination, base, samples, native)
        path = destination / "numerical/reconstruction.csv"
        path.write_bytes(path.read_bytes() + b"\n")
        return result

    monkeypatch.setattr(ancient_three_taxon, "compute", changed)
    output = tmp_path / "changed-product"
    with pytest.raises(LRARefusal):
        sample_weighting.run(root, output, three_taxon_panel=True)
    assert not (output / "result.json").exists()
