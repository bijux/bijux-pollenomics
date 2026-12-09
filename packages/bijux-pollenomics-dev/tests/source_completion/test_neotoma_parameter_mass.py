"""The native Swedish pollen denominator stays visible beside literal PPE leads."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.neotoma_parameter_mass import publish

REPOSITORY = Path(__file__).resolve().parents[4]


def test_parameter_name_mass_closes_real_pollen_bins_without_lra_admission(
    tmp_path: Path,
) -> None:
    report = publish(REPOSITORY, tmp_path)
    rows = list(csv.DictReader((tmp_path / "bins.csv").open(newline="")))
    assert len(rows) == 39
    assert report["candidate_parameter_name_count"] == 20
    assert report["lra_admitted_samples"] == 0
    assert report["scientific_admission_allowed"] is False
    assert all(
        int(row["all_native_nisp"])
        == int(row["literal_parameter_name_nisp"]) + int(row["unmatched_name_nisp"])
        and row["lra_admitted"] == "False"
        for row in rows
    )
    source_sites = report["sites"]
    assert isinstance(source_sites, list)
    assert all(isinstance(row, dict) for row in source_sites)
    sites = {row["site"]: row for row in source_sites}
    assert sites["Abborrtjärnen"]["literal_parameter_name_nisp"] == 81970
    assert sites["Bussjösjön"]["literal_parameter_name_nisp"] == 10752
    assert sites["Bökesjön"]["literal_parameter_name_nisp"] == 14512
    assert sites["Bökesjön"]["leading_unmatched_native_names"][0] == {
        "name": "Corylus",
        "count": 9596,
    }
    governed = REPOSITORY / "docs/report/source-relations/neotoma/parameter-coverage"
    assert (tmp_path / "bins.csv").read_bytes() == (governed / "bins.csv").read_bytes()
    assert (tmp_path / "report.json").read_bytes() == (
        governed / "report.json"
    ).read_bytes()


def test_coverage_uses_the_bytes_identified_when_source_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import shutil

    from bijux_pollenomics_dev.source_completion import neotoma_parameter_mass as owner

    for path in (
        owner.PARAMETERS,
        owner.POLLEN / "config.json",
        owner.POLLEN / "exclusions.csv",
        *(
            owner.POLLEN / "prepared" / f"dataset-{dataset}.json"
            for dataset in owner.DATASETS
        ),
    ):
        destination = tmp_path / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPOSITORY / path, destination)
    parameter_path = tmp_path / owner.PARAMETERS
    original = parameter_path.read_bytes()
    original_loads = json.loads
    changed = False

    def replace_after_parse(payload: str | bytes, *args: Any, **kwargs: Any) -> object:
        nonlocal changed
        parsed = original_loads(payload, *args, **kwargs)
        if not changed:
            changed = True
            parameter_path.write_bytes(original + b"\n")
        return parsed

    monkeypatch.setattr(json, "loads", replace_after_parse)
    report = owner.publish(tmp_path, tmp_path / "output")
    assert (
        cast(list[dict[str, object]], report["inputs"])[0]["sha256"]
        == hashlib.sha256(original).hexdigest()
    )


def test_coverage_binds_later_prepared_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import shutil

    from bijux_pollenomics_dev.source_completion import neotoma_parameter_mass as owner

    paths = [
        owner.PARAMETERS,
        owner.POLLEN / "config.json",
        owner.POLLEN / "exclusions.csv",
    ]
    paths.extend(
        owner.POLLEN / "prepared" / f"dataset-{dataset}.json"
        for dataset in owner.DATASETS
    )
    for path in paths:
        destination = tmp_path / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPOSITORY / path, destination)
    target = tmp_path / paths[-1]
    original = target.read_bytes()
    original_loads = json.loads

    def replace_after_parse(payload: str | bytes, *args: Any, **kwargs: Any) -> object:
        parsed = original_loads(payload, *args, **kwargs)
        if (
            isinstance(parsed, dict)
            and str(parsed.get("dataset_id")) == owner.DATASETS[-1]
        ):
            target.write_bytes(original + b"\n")
        return parsed

    monkeypatch.setattr(json, "loads", replace_after_parse)
    report = owner.publish(tmp_path, tmp_path / "output")
    assert (
        cast(list[dict[str, object]], report["inputs"])[-1]["sha256"]
        == hashlib.sha256(original).hexdigest()
    )


def test_landclim_publishers_retain_shared_identity_import(tmp_path: Path) -> None:
    import hashlib

    from bijux_pollenomics_dev.source_completion import (
        landclim_parameter_binding,
        landclim_parameter_correspondence,
        landclim_taxonomy_mass,
    )

    source = tmp_path / "input.txt"
    source.write_bytes(b"source")
    expected = {
        "path": "input.txt",
        "bytes": 6,
        "sha256": hashlib.sha256(b"source").hexdigest(),
    }
    for owner in (
        landclim_parameter_binding,
        landclim_parameter_correspondence,
        landclim_taxonomy_mass,
    ):
        assert owner._identity(source, tmp_path) == expected
