"""Keep private overlap evidence legible, source-complete and non-overwriting."""

import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics.core.filesystem import OwnedTreeWriter
from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.source_completion.repeat_datasets import products


def pair() -> dict[str, Any]:
    return {
        "site_id": "site:<unsafe>",
        "first_dataset_id": "dataset:a",
        "second_dataset_id": "dataset:b",
        "decision": "unresolved_overlap_keep_separate",
        "depth_unit_comparison": "source_depth_unit_not_recorded",
        "source_profiles": {
            "dataset:a": [
                {"reported_depth": -2, "sample_ids": ["sample:1", "sample:2"]}
            ],
            "dataset:b": [{"reported_depth": -2, "sample_ids": ["sample:3"]}],
        },
        "horizons": [
            {
                "reported_depth": -2,
                "first_sample_ids": ["sample:1", "sample:2"],
                "second_sample_ids": ["sample:3"],
                "literal_pollen_vectors_equal": None,
            }
        ],
    }


def test_csv_nested_null_and_signed_values_survive_roundtrip() -> None:
    original = pair()
    encoded = products.decision_csv([original]).decode()
    decoded = next(csv.DictReader(io.StringIO(encoded)))
    assert {key: json.loads(value) for key, value in decoded.items()} == original


@pytest.mark.parametrize("prefix", ["=", "+", "-", "@", " \t-"])
def test_formula_like_source_labels_are_refused(prefix: str) -> None:
    row = pair()
    row["site_id"] = prefix + "1+2"
    with pytest.raises(ValueError, match="spreadsheet"):
        products.decision_csv([row])


def test_overlap_rendering_retains_ambiguous_ids_and_escapes_source_text() -> None:
    raw = products.depth_overlap_svg([pair()])
    document = ET.fromstring(raw)
    text = " ".join(document.itertext())
    assert all(identity in text for identity in ("sample:1", "sample:2", "sample:3"))
    assert "unresolved comparison" in text and "not aligned physical horizons" in text
    assert all(
        circle.get("fill") == "#8291a3"
        for circle in document.findall(".//{http://www.w3.org/2000/svg}circle")
    )
    assert len(document.findall(".//{http://www.w3.org/2000/svg}circle")) == 2
    assert "Each strip has its own scale" in text
    assert b"<unsafe>" not in raw and b"&lt;unsafe&gt;" in raw


def test_private_bundle_is_hashed_and_existing_evidence_is_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        "bijux_pollenomics_dev.source_completion.repeat_datasets.products.subprocess.check_output",
        lambda *a, **k: "revision\n",
    )
    product = {
        "pairs": [pair()],
        "selected_datasets": ["dataset:a", "dataset:b"],
        "selected_samples": 3,
        "register_sha256": "a" * 64,
        "scientific_admission": "not established",
    }
    output = tmp_path / "artifacts/repeat-review"
    products.publish(tmp_path, output, product, ["source comparison"])
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["selected_samples"] == 3
    assert output.stat().st_mode & 0o077 == 0
    before = {p.name: p.read_bytes() for p in output.iterdir()}
    for name, digest in manifest["product_sha256"].items():
        assert sha256((output / name).read_bytes()).hexdigest() == digest
        assert (output / name).stat().st_mode & 0o077 == 0
    with pytest.raises(ReportRebuildError, match="absent"):
        products.publish(tmp_path, output, product, ["source comparison"])
    assert {p.name: p.read_bytes() for p in output.iterdir()} == before


def test_unpaired_depth_remains_visible_on_its_own_strip() -> None:
    row = pair()
    row["source_profiles"]["dataset:a"].append(
        {"reported_depth": 8, "sample_ids": ["sample:unpaired"]}
    )
    document = ET.fromstring(products.depth_overlap_svg([row]))
    assert "sample:unpaired" in " ".join(document.itertext())
    assert len(document.findall(".//{http://www.w3.org/2000/svg}circle")) == 3


def test_nonfinite_rendered_range_is_refused() -> None:
    row = pair()
    row["source_profiles"]["dataset:a"] = [
        {"reported_depth": depth, "sample_ids": [str(depth)]}
        for depth in (-1e308, 1e308)
    ]
    with pytest.raises(ValueError, match="plotted finitely"):
        products.depth_overlap_svg([row])


def test_parent_replacement_during_encoding_refuses_private_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent = tmp_path / "artifacts" / "review"
    parent.mkdir(parents=True)
    original = parent.with_name("preserved")
    encoder = products.decision_csv

    def replace_parent(rows: list[dict[str, Any]]) -> bytes:
        parent.rename(original)
        parent.mkdir()
        return encoder(rows)

    monkeypatch.setattr(products, "decision_csv", replace_parent)
    monkeypatch.setattr(
        "bijux_pollenomics_dev.source_completion.repeat_datasets.products.subprocess.check_output",
        lambda *a, **k: "revision\n",
    )
    product = {
        "pairs": [pair()],
        "selected_datasets": ["dataset:a", "dataset:b"],
        "selected_samples": 3,
        "register_sha256": "a" * 64,
        "scientific_admission": "not established",
    }
    with pytest.raises(ValueError, match="parent changed"):
        products.publish(tmp_path, parent / "output", product, ["synthetic control"])
    assert not (parent / "output").exists()
    assert not (original / "output").exists()


def test_documented_depth_unit_is_visible_without_claiming_physical_alignment() -> None:
    row = pair()
    row["documented_depth_unit"] = "cm"
    text = " ".join(ET.fromstring(products.depth_overlap_svg([row])).itertext())
    assert "depths: cm (documented Neotoma profile)" in text
    assert "not aligned physical horizons" in text


def test_replaced_authored_file_refuses_private_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    destination = artifacts / "review"
    original = OwnedTreeWriter.write_bytes

    def replace_leaf(writer: Any, relative: str, content: bytes) -> None:
        original(writer, relative, content)
        if relative == "manifest.json":
            target = destination / "repeat-dataset-decisions.csv"
            target.rename(destination / "original-decisions.csv")
            target.write_bytes(b"different source decision")

    monkeypatch.setattr(OwnedTreeWriter, "write_bytes", replace_leaf)
    monkeypatch.setattr(
        "bijux_pollenomics_dev.source_completion.repeat_datasets.products.subprocess.check_output",
        lambda *a, **k: "revision\n",
    )
    product = {
        "pairs": [pair()],
        "selected_datasets": ["dataset:a", "dataset:b"],
        "selected_samples": 3,
        "register_sha256": "a" * 64,
        "scientific_admission": "not established",
    }
    with pytest.raises(ValueError, match="identity|changed"):
        products.publish(tmp_path, destination, product, ["synthetic control"])
