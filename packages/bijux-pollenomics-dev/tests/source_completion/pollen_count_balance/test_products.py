"""Private audit publication retains source identities and refuses unsafe destinations."""

from __future__ import annotations

import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
from typing import Any
from xml.etree import ElementTree as ET

import pytest

from bijux_pollenomics_dev.source_completion.pollen_count_balance import products
from bijux_pollenomics_dev.source_completion.pollen_count_balance.schema import (
    OBSERVATION_TEXT,
    SAMPLE_INTEGERS,
    SAMPLE_TEXT,
    SOURCE_JSON,
)


def product() -> dict[str, Any]:
    sample = {
        **dict.fromkeys(SAMPLE_TEXT),
        **dict.fromkeys(SAMPLE_INTEGERS, 0),
        "sample_id": "sample",
        "fractional_pollen_rows": 1,
        "retained_screen_status": "refused",
    }
    observation = {
        **dict.fromkeys(OBSERVATION_TEXT),
        **dict.fromkeys(SOURCE_JSON),
        "sample_id": "sample",
        "observation_id": "observation",
        "numeric_token": "1.125",
        "reader_count_reasons": ["count_is_not_finite_integer"],
    }
    return {
        "register_sha256": "a" * 64,
        "source_snapshot_id": "source",
        "counts": {"samples": 1, "observations": 1, "datasets": 1},
        "accounting_dispositions": {"reader_refused": 1},
        "samples": [sample],
        "observations": [observation],
        "denominator_constraints": [
            {"dataset_id": "dataset", "original_terrestrial_sum": None}
        ],
    }


def test_svg_is_source_count_accounting_not_grains() -> None:
    raw = products.exclusions_svg(product())
    root = ET.fromstring(raw)
    text = " ".join(root.itertext())
    assert "observation rows" in text
    assert "not approved pollen denominators or measured grains" in text
    assert "blocked values remain null" in text
    assert "a" * 64 in text


def test_output_cannot_escape_artifacts_or_replace_existing(tmp_path: Path) -> None:
    (tmp_path / "artifacts").mkdir()
    for destination in [tmp_path / "public", tmp_path / "artifacts"]:
        with pytest.raises(ValueError, match="new ordinary directory"):
            products.publish(tmp_path, destination, product(), ["source-command"])
    (tmp_path / "artifacts" / "link").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="new ordinary directory"):
        products.publish(
            tmp_path, tmp_path / "artifacts/link/export", product(), ["source-command"]
        )


def test_private_peers_are_checksummed_and_round_trip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pq = pytest.importorskip("pyarrow.parquet")
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kwargs: "b" * 40 + "\n"
    )
    out = tmp_path / "artifacts" / "private-audit"
    manifest = products.publish(tmp_path, out, product(), ["source-command"])
    assert out.stat().st_mode & 0o077 == 0
    for name, digest in manifest["product_sha256"].items():
        assert sha256((out / name).read_bytes()).hexdigest() == digest
        assert (out / name).stat().st_mode & 0o077 == 0
    assert (out / "manifest.json").stat().st_mode & 0o077 == 0
    assert (
        json.loads((out / "manifest.json").read_bytes())["rights_status"]
        == "per_source_count_grants_and_explicit_refusals"
    )
    observation = pq.read_table(out / "observation-ledger.parquet").to_pylist()[0]
    assert observation["numeric_token"] == "1.125"
    assert observation["observation_id"] == "observation"
    assert observation["source_context_json"] == "null"
    assert (
        pq.read_table(out / "sample-count-balance.parquet").to_pylist()
        == product()["samples"]
    )
    with pytest.raises(ValueError):
        products.publish(tmp_path, out, product(), ["source-command"])


def test_observation_schema_preserves_nontext_source_fields() -> None:
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    row = product()["observations"][0]
    empty = products.parquet_bytes([row], {}, kind="observation")
    row["source_context"] = {"interpretation": "unresolved"}
    structured = products.parquet_bytes([row], {}, kind="observation")
    first = pq.read_table(pa.BufferReader(empty))
    second = pq.read_table(pa.BufferReader(structured))
    assert first.schema == second.schema
    assert json.loads(second.to_pylist()[0]["source_context_json"]) == {
        "interpretation": "unresolved"
    }


@pytest.mark.parametrize("redirected", [False, True])
def test_replaced_validated_parent_refuses_before_creating_bundle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, redirected: bool
) -> None:
    pytest.importorskip("pyarrow")
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    parent = artifacts / "private-counts"
    parent.mkdir()
    (parent / "essential.txt").write_bytes(b"preserved original")
    survivor = artifacts / "original-counts-parent"
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kwargs: "b" * 40 + "\n"
    )
    encode = products.parquet_bytes
    swapped = False

    def replace_parent(
        rows: list[dict[str, Any]], metadata: dict[str, Any], *, kind: str
    ) -> bytes:
        nonlocal swapped
        if not swapped:
            parent.rename(survivor)
            if redirected:
                parent.symlink_to(outside, target_is_directory=True)
            else:
                parent.mkdir()
                (parent / "competing.txt").write_bytes(b"preserved competing entry")
            swapped = True
        return encode(rows, metadata, kind=kind)

    monkeypatch.setattr(products, "parquet_bytes", replace_parent)
    with pytest.raises(ValueError, match="parent changed|redirected"):
        products.publish(
            tmp_path, parent / "count-balance", product(), ["source-command"]
        )
    assert (survivor / "essential.txt").read_bytes() == b"preserved original"
    assert not (survivor / "count-balance").exists()
    assert not (outside / "count-balance").exists()
    assert not (parent / "count-balance").exists()
    if not redirected:
        assert (parent / "competing.txt").read_bytes() == b"preserved competing entry"


def test_empty_csv_retains_declared_columns_without_fabricated_records() -> None:
    raw = products.csv_bytes([], columns=("sample_id", "reason"))
    reader = csv.DictReader(io.StringIO(raw.decode()))
    assert reader.fieldnames == ["sample_id", "reason"]
    assert list(reader) == []


def test_declared_csv_columns_refuse_silent_field_loss() -> None:
    with pytest.raises(ValueError, match="fields not in fieldnames"):
        products.csv_bytes(
            [{"sample_id": "sample", "unreported": None}], columns=("sample_id",)
        )
    with pytest.raises(ValueError, match="distinct"):
        products.csv_bytes([], columns=("sample_id", "sample_id"))
