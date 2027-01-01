"""The native Swedish pollen denominator stays visible beside literal PPE leads."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import shutil
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.neotoma_parameter_mass import (
    DATASETS,
    PARAMETERS,
    POLLEN,
    publish,
)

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


@pytest.fixture
def writable_sources(tmp_path: Path) -> Path:
    """Copy the six real report inputs for controlled changes."""
    for relative in (
        PARAMETERS,
        POLLEN / "config.json",
        POLLEN / "exclusions.csv",
        *(POLLEN / "prepared" / f"dataset-{dataset}.json" for dataset in DATASETS),
    ):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPOSITORY / relative, target)
    return tmp_path


def _assert_refused(source: Path, reason: str) -> None:
    output = source / "output"
    with pytest.raises(ValueError, match=reason):
        publish(source, output)
    assert not output.exists()


@pytest.mark.parametrize(
    ("changed_counts", "reason"),
    [
        ({"Alnus": -1000, "Betula": 2779}, "nonnegative integers"),
        ({"Alnus": 284.0}, "nonnegative integers"),
        ({"Amaranthaceae": False}, "nonnegative integers"),
        ({"Amaranthaceae": None}, "16-taxon roster"),
    ],
    ids=("same-total-negative", "float-count", "boolean-zero", "missing-zero-taxon"),
)
def test_retained_panel_requires_exact_native_counts(
    writable_sources: Path, changed_counts: dict[str, int | float | None], reason: str
) -> None:
    path = writable_sources / POLLEN / "prepared/dataset-19913.json"
    prepared = json.loads(path.read_bytes())
    counts = prepared["bins"]["0"]["counts"]
    assert counts["Alnus"] == 284 and counts["Betula"] == 1495
    for name, count in changed_counts.items():
        if count is None:
            del counts[name]
        else:
            counts[name] = count
    path.write_text(json.dumps(prepared), encoding="utf-8")
    _assert_refused(writable_sources, reason)


@pytest.mark.parametrize(
    ("field", "value"), [("all_nisp_count", 7121.0), ("closed_nisp_count", 1934.0)]
)
def test_retained_denominators_require_integers(
    writable_sources: Path, field: str, value: float
) -> None:
    path = writable_sources / POLLEN / "prepared/dataset-19913.json"
    prepared = json.loads(path.read_bytes())
    assert prepared["bins"]["0"][field] == value
    prepared["bins"]["0"][field] = value
    path.write_text(json.dumps(prepared), encoding="utf-8")
    _assert_refused(writable_sources, "denominators do not close")


def test_duplicate_taxon_key_cannot_replace_a_prepared_count(
    writable_sources: Path,
) -> None:
    path = writable_sources / POLLEN / "prepared/dataset-19913.json"
    raw = path.read_bytes()
    target = b'"Betula": 1495'
    assert target in raw
    path.write_bytes(raw.replace(target, b'"Betula": 0, ' + target, 1))
    _assert_refused(writable_sources, "duplicate key: Betula")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("age_bin_width_cal_bp", 250),
        ("age_bin_width_cal_bp", 500.0),
        ("closed_taxa", []),
    ],
)
def test_design_cannot_relabel_the_retained_bins(
    writable_sources: Path, field: str, value: int | float | list[str]
) -> None:
    path = writable_sources / POLLEN / "config.json"
    design = json.loads(path.read_bytes())
    design[field] = value
    path.write_text(json.dumps(design), encoding="utf-8")
    _assert_refused(writable_sources, "design or declared bin width changed")


def test_duplicate_parameter_name_is_refused_even_when_unmatched(
    writable_sources: Path,
) -> None:
    path = writable_sources / PARAMETERS
    parameters = json.loads(path.read_bytes())
    unmatched = [row for row in parameters["rows"] if not row["source_concepts"]]
    unmatched[1]["parameter_source_name"] = unmatched[0]["parameter_source_name"]
    path.write_text(json.dumps(parameters), encoding="utf-8")
    _assert_refused(writable_sources, "parameter names must be nonblank and unique")


@pytest.mark.parametrize(
    ("field", "wrong_id"),
    [("record_id", "neotoma-dataset:53995"), ("group_id", "neotoma-site:28869")],
)
@pytest.mark.parametrize("configured", (True, False), ids=("configured", "prepared"))
def test_dataset_cannot_borrow_a_record_or_group_from_another_site(
    writable_sources: Path, field: str, wrong_id: str, configured: bool
) -> None:
    if configured:
        path = writable_sources / POLLEN / "config.json"
        candidate = json.loads(path.read_bytes())
        candidate["sites"]["19913"][field] = wrong_id
    else:
        path = writable_sources / POLLEN / "prepared/dataset-19913.json"
        candidate = json.loads(path.read_bytes())
        candidate[field] = wrong_id
    path.write_text(json.dumps(candidate), encoding="utf-8")
    _assert_refused(writable_sources, "site identity")


def test_parameter_rows_cannot_share_a_review_concept(writable_sources: Path) -> None:
    path = writable_sources / PARAMETERS
    parameters = json.loads(path.read_bytes())
    taxa = {row["parameter_source_name"]: row for row in parameters["rows"]}
    assert taxa["Picea abies"]["source_concepts"]
    assert taxa["Betula"]["source_concepts"]
    taxa["Betula"]["source_concepts"].append(taxa["Picea abies"]["source_concepts"][0])
    path.write_text(json.dumps(parameters), encoding="utf-8")
    _assert_refused(
        writable_sources, "source concept review IDs must be nonblank and unique"
    )


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("site_id", "28869", "site or dataset differs"),
        ("age_bin_upper_cal_bp_exclusive", "6499", "bin or declared bounds differ"),
        ("taxon_native", "Alnus", "disjoint native roster"),
        ("excluded_nisp_count", "+1", "require canonical integers"),
    ],
    ids=(
        "other-site",
        "wrong-bin-bound",
        "panel-exclusion-overlap",
        "noncanonical-count",
    ),
)
def test_accounting_qualifies_exclusions_even_outside_common_bins(
    writable_sources: Path, field: str, value: str, reason: str
) -> None:
    path = writable_sources / POLLEN / "exclusions.csv"
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        fields = reader.fieldnames
    assert fields is not None
    row = next(
        item
        for item in rows
        if item["dataset_id"] == "19913" and item["age_bin_index"] == "12"
    )
    row[field] = value
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    _assert_refused(writable_sources, reason)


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


def test_parameter_panel_requires_an_axis_not_a_scalar_string() -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_parameter_mass import (
        partition_reported_counts,
    )

    assert partition_reported_counts({"Al": 2, "Alnus": 3}, {"Alnus"}, 5) == (3, 2)
    with pytest.raises((TypeError, ValueError), match="panel"):
        partition_reported_counts({"Al": 2, "Alnus": 3}, "Alnus", 5)
