"""Verify native shared-dating evidence without releasing source records."""

import json
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.neotoma import (
    dating_control_account as account,
)
from bijux_pollenomics_dev.source_completion.neotoma import (
    dating_control_lineage as lineage,
)


def test_retained_native_pairs_and_distinct_assays() -> None:
    root = Path(__file__).resolve().parents[5]
    review = account.review(root)
    pairs = {item["dataset_id"]: item for item in review["dataset_pairs"]}
    assert set(pairs) == {4042, 19909, 21790, 45311, 45314}
    assert len(pairs[19909]["pair"]["shared_assays"]) == 6
    assert len(pairs[21790]["pair"]["shared_assays"]) == 6
    assert {row["thickness"] for row in pairs[21790]["pair"]["shared_assays"]} == {
        "different_or_missing"
    }
    assert all(
        pairs[dataset]["pair"]["relationship"] == "unresolved_no_shared_assay_witness"
        for dataset in (4042, 45311, 45314)
    )
    witness = review["distinct_documented_assays"]
    assert witness["dataset_id"] == 21790
    assert witness["source_depths_differ"] and witness["reported_ages_differ"]
    assert len(set(witness["geochron_ids"])) == 2
    assert len(set(witness["laboratory_ids"])) == 2
    assert witness["independence_of_material_or_calibration"] == "not_established"
    assert review["paired_cereal_extrema"]["status"] == "refused"

    native = json.loads((root / account.RAW / "part-005.json").read_bytes())
    site = next(
        item["site"]
        for item in native["rows"]
        if item["site"]["dataset"]["datasetid"] == 21790
    )
    chronology = next(
        item["chronology"]
        for item in site["collectionunit"]["chronologies"]
        if item["chronology"]["chronologyid"] == witness["chronology_id"]
    )
    selected = [
        item
        for item in chronology["chroncontrols"]
        if item["geochron"]["geochronid"] in witness["geochron_ids"]
    ]
    assert len(selected) == 2
    assert selected[0]["depth"] != selected[1]["depth"]
    assert (
        selected[0]["geochron"]["geochronage"] != selected[1]["geochron"]["geochronage"]
    )
    assert {item["geochron"]["labnumber"] for item in selected} == set(
        witness["laboratory_ids"]
    )


def test_foreign_control_owner_and_non_artifact_output_refuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[5]
    monkeypatch.setattr(lineage, "__file__", str(root / "artifacts/foreign-owner.py"))
    with pytest.raises(ValueError, match="owner differs"):
        account.review(root)
    monkeypatch.setattr(
        "sys.argv",
        [
            "account",
            "--repository",
            str(root),
            "--output",
            str(root / "not-allowed.json"),
        ],
    )
    with pytest.raises(ValueError, match="limited to repository artifacts"):
        account.main()


def test_source_hash_refuses_changed_git_blob(tmp_path: Path) -> None:
    root = tmp_path / "source"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    source = root / "metadata.json"
    source.write_text('{"datum": 1}\n', encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "metadata.json"], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "commit",
            "-qm",
            "source",
        ],
        check=True,
    )
    assert account._pin(root, Path("metadata.json"))
    source.write_text('{"datum": 2}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="differs from selected Git blob"):
        account._pin(root, Path("metadata.json"))
