"""Versioned source-access evidence preserves unknown and recorded status."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.adna.species.homo_sapiens.release_manifest import (
    validate_release_manifest_identity,
)
from bijux_pollenomics.collection.sources.aadr.download import download_aadr_anno_files
from bijux_pollenomics.collection.sources.aadr.materialization.accountability import (
    materialize_aadr_source_accountability,
)
from bijux_pollenomics.collection.sources.aadr.resolution import resolve_aadr_release

from ..materialization.accountability.support import HEADER
from .support import metadata, publish, snapshot


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_opt_in_manifest_binds_selected_file_entries(tmp_path: Path) -> None:
    values = (b"one", b"two")
    source: Any = metadata(values)
    source["data"][0]["files"][0]["restricted"] = False
    original = deepcopy(source)

    def fetch(url: str, **_kwargs: object) -> bytes:
        return values[int(url.rsplit("/", 1)[1]) - 1]

    result = download_aadr_anno_files(
        tmp_path / "collection",
        "v66",
        fetch_binary_fn=fetch,
        fetch_release_history_metadata_fn=lambda: source,
        write_json_fn=write_json,
        access_evidence=True,
    )
    manifest = json.loads(result.manifest_path.read_text())
    assert manifest["access_evidence_schema"] == "aadr-selected-file-access-v1"
    first, second = manifest["anno_files"]
    assert first["access_evidence"]["status"] == "explicit_false"
    assert second["access_evidence"]["status"] == "unknown"
    assert first["access_evidence"]["selected_entry"] == original["data"][0]["files"][0]
    assert (
        second["access_evidence"]["selected_entry"] == original["data"][0]["files"][1]
    )
    assert source == original
    validate_release_manifest_identity(manifest, result.version_dir)
    before = snapshot(tmp_path / "collection")
    with pytest.raises(ValueError, match="schema|format|migration"):
        publish(tmp_path / "collection", values)
    assert snapshot(tmp_path / "collection") == before
    for field, value in (("status", "explicit_false"), ("snapshot_sha256", "0" * 64)):
        altered = deepcopy(manifest)
        altered["anno_files"][1]["access_evidence"][field] = value
        with pytest.raises(ValueError, match="access|snapshot"):
            validate_release_manifest_identity(altered, result.version_dir)
    for metadata_field, metadata_value in (
        ("id", 999),
        ("filename", "v66.1240K.foreign.anno"),
        ("filesize", 999),
    ):
        altered = deepcopy(manifest)
        evidence = altered["anno_files"][0]["access_evidence"]
        evidence["selected_entry"]["dataFile"][metadata_field] = metadata_value
        encoded = json.dumps(
            evidence["selected_entry"],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
        evidence["snapshot_sha256"] = hashlib.sha256(encoded).hexdigest()
        with pytest.raises(ValueError, match="access"):
            validate_release_manifest_identity(altered, result.version_dir)
    altered = deepcopy(manifest)
    altered["access_evidence_schema"] = "unknown-future-schema"
    with pytest.raises(ValueError, match="schema"):
        validate_release_manifest_identity(altered, result.version_dir)
    for flag in (True, None, 0, "false"):
        altered = deepcopy(manifest)
        evidence = altered["anno_files"][0]["access_evidence"]
        evidence["selected_entry"]["restricted"] = flag
        encoded = json.dumps(
            evidence["selected_entry"],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
        evidence["snapshot_sha256"] = hashlib.sha256(encoded).hexdigest()
        with pytest.raises(ValueError, match="access"):
            validate_release_manifest_identity(altered, result.version_dir)


def test_versioned_publication_does_not_replace_legacy_release(tmp_path: Path) -> None:
    root = tmp_path / "collection"
    values = (b"one", b"two")
    publish(root, values)
    before = snapshot(root)
    calls: list[str] = []

    def fetch(url: str, **_kwargs: object) -> bytes:
        calls.append(url)
        return values[int(url.rsplit("/", 1)[1]) - 1]

    with pytest.raises(ValueError, match="schema|format|migration"):
        download_aadr_anno_files(
            root,
            "v66",
            fetch_binary_fn=fetch,
            fetch_release_history_metadata_fn=lambda: metadata(values),
            write_json_fn=write_json,
            access_evidence=True,
        )
    assert calls == []
    assert snapshot(root) == before


def test_selected_snapshot_does_not_follow_mutation_of_source_metadata() -> None:
    source: Any = metadata((b"one", b"two"))
    source["data"][0]["files"][0]["restricted"] = False
    resolved = resolve_aadr_release("v66", source, capture_access_evidence=True)
    source["data"][0]["files"][0]["restricted"] = True
    snapshot_json = resolved.anno_files[0].selected_entry_json
    assert snapshot_json is not None
    assert json.loads(snapshot_json)["restricted"] is False


def test_accountability_binds_versioned_manifest_and_refuses_tampering(
    tmp_path: Path,
) -> None:
    row = ("sample", "Sweden", "Direct", "100", "10", "110-90 BP", "59", "18", "source")
    content = (HEADER + "\n" + "\t".join(row) + "\n").encode()
    values = (content, content)
    data_root = tmp_path / "data"
    result = download_aadr_anno_files(
        data_root / "aadr",
        "v66",
        fetch_binary_fn=lambda _url, **_kwargs: content,
        fetch_release_history_metadata_fn=lambda: metadata(values),
        write_json_fn=write_json,
        access_evidence=True,
    )
    receipt = materialize_aadr_source_accountability(data_root, "v66")
    before = receipt.output_path.read_bytes()
    manifest_identity = receipt.receipt["release_manifest"]
    assert isinstance(manifest_identity, dict)
    assert (
        manifest_identity["sha256"]
        == hashlib.sha256(result.manifest_path.read_bytes()).hexdigest()
    )
    payload = json.loads(result.manifest_path.read_text())
    payload["anno_files"][0]["access_evidence"]["status"] = "explicit_false"
    result.manifest_path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="access"):
        materialize_aadr_source_accountability(data_root, "v66")
    assert receipt.output_path.read_bytes() == before
