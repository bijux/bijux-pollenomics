"""Prospective source-size and observed-byte evidence remain distinct."""

from collections.abc import Callable
from copy import deepcopy
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.adna.species.homo_sapiens.release_manifest import (
    validate_release_manifest_identity,
)
from bijux_pollenomics.collection.sources.aadr.download import download_aadr_anno_files
from bijux_pollenomics.collection.sources.aadr.materialization.inputs import (
    load_aadr_release_inputs,
)

from ..materialization.accountability.support import HEADER
from .support import metadata, publish, snapshot


def _write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data))


def _record_fetch(calls: list[str]) -> Callable[..., bytes]:
    def fetch(url: str, **kwargs: object) -> bytes:
        calls.append(url)
        return b""

    return fetch


def _publish(
    root: Path, source: dict[str, object], values: tuple[bytes, bytes], **options: Any
) -> Any:
    return download_aadr_anno_files(
        root,
        "v66",
        fetch_binary_fn=lambda url, **kwargs: values[int(url.rsplit("/", 1)[1]) - 1],
        fetch_release_history_metadata_fn=lambda: source,
        write_json_fn=_write_json,
        **options,
    )


def test_unknown_size_evidence_reaches_both_consumers(tmp_path: Path) -> None:
    value = (
        HEADER
        + "\n"
        + "\t".join(
            (
                "sample",
                "Sweden",
                "Direct",
                "100",
                "10",
                "110-90 BP",
                "59",
                "18",
                "source",
            )
        )
        + "\n"
    ).encode()
    values = (value, value)
    source: Any = metadata(values)
    del source["data"][0]["files"][0]["dataFile"]["filesize"]
    source["data"][0]["files"][1]["dataFile"]["filesize"] = None
    original = deepcopy(source)
    data = tmp_path / "data"
    result = _publish(
        data / "aadr", source, values, access_evidence=True, size_evidence=True
    )
    manifest = json.loads(result.manifest_path.read_text())
    assert manifest["size_evidence_schema"] == "aadr-selected-file-size-v1"
    first, second = manifest["anno_files"]
    assert first["filesize"] is second["filesize"] is None
    assert first["size_evidence"] == {
        "source_status": "absent",
        "observed_bytes": len(value),
    }
    assert second["size_evidence"] == {
        "source_status": "null",
        "observed_bytes": len(value),
    }
    assert source == original
    validate_release_manifest_identity(manifest, result.version_dir)
    inputs = load_aadr_release_inputs(data, "v66")
    assert all(t.source.source_byte_count == len(value) for t in inputs.source_tables)
    for field, invalid in (
        ("source_status", "declared"),
        ("observed_bytes", len(value) + 1),
        ("observed_bytes", True),
        ("observed_bytes", -1),
    ):
        altered = deepcopy(manifest)
        altered["anno_files"][0]["size_evidence"][field] = invalid
        with pytest.raises(ValueError, match="size"):
            validate_release_manifest_identity(altered, result.version_dir)
        result.manifest_path.write_text(json.dumps(altered))
        with pytest.raises(ValueError, match="size"):
            load_aadr_release_inputs(data, "v66")
    result.manifest_path.write_text(json.dumps(manifest))
    for mutation in ("schema", "access", "partial"):
        altered = deepcopy(manifest)
        if mutation == "schema":
            altered["size_evidence_schema"] = "unsupported"
        elif mutation == "access":
            altered.pop("access_evidence_schema")
        else:
            altered["anno_files"][0].pop("size_evidence")
        with pytest.raises(ValueError, match="schema|evidence"):
            validate_release_manifest_identity(altered, result.version_dir)
    before = snapshot(data / "aadr")
    calls: list[str] = []
    with pytest.raises(ValueError, match="migration|schema"):
        download_aadr_anno_files(
            data / "aadr",
            "v66",
            fetch_binary_fn=_record_fetch(calls),
            fetch_release_history_metadata_fn=lambda: source,
            write_json_fn=_write_json,
            access_evidence=True,
        )
    assert not calls
    assert snapshot(data / "aadr") == before
    path = result.version_dir / first["dataset_name"] / first["filename"]
    path.write_bytes(b"X" + value[1:])
    with pytest.raises(ValueError, match="md5"):
        validate_release_manifest_identity(manifest, result.version_dir)
    with pytest.raises(ValueError, match="md5"):
        load_aadr_release_inputs(data, "v66")


def test_legacy_unknown_size_retains_its_source_status(tmp_path: Path) -> None:
    value = (
        HEADER
        + "\n"
        + "\t".join(
            (
                "sample",
                "Sweden",
                "Direct",
                "100",
                "10",
                "110-90 BP",
                "59",
                "18",
                "source",
            )
        )
        + "\n"
    ).encode()
    source: Any = metadata((value, value))
    del source["data"][0]["files"][0]["dataFile"]["filesize"]
    source["data"][0]["files"][1]["dataFile"]["filesize"] = None
    data = tmp_path / "data"
    result = _publish(
        data / "aadr", source, (value, value), access_evidence=True, size_evidence=True
    )
    manifest = json.loads(result.manifest_path.read_text())
    manifest["access_evidence_schema"] = "aadr-selected-file-access-v1"
    for row in manifest["anno_files"]:
        row["filesize"] = 0
    result.manifest_path.write_text(json.dumps(manifest))

    validate_release_manifest_identity(manifest, result.version_dir)
    assert [
        row["size_evidence"]["source_status"] for row in manifest["anno_files"]
    ] == ["absent", "null"]
    assert all(
        table.source.source_byte_count == len(value)
        for table in load_aadr_release_inputs(data, "v66").source_tables
    )
    before = snapshot(data / "aadr")
    calls: list[str] = []
    with pytest.raises(ValueError, match="migration|schema"):
        download_aadr_anno_files(
            data / "aadr",
            "v66",
            fetch_binary_fn=_record_fetch(calls),
            fetch_release_history_metadata_fn=lambda: source,
            write_json_fn=_write_json,
            access_evidence=True,
            size_evidence=True,
        )
    assert not calls
    assert snapshot(data / "aadr") == before


def test_new_size_evidence_refuses_migration_before_fetch(tmp_path: Path) -> None:
    root = tmp_path / "collection"
    values = (b"one", b"two")
    publish(root, values)
    before = snapshot(root)
    calls: list[str] = []
    with pytest.raises(ValueError, match="migration|schema"):
        download_aadr_anno_files(
            root,
            "v66",
            fetch_binary_fn=_record_fetch(calls),
            fetch_release_history_metadata_fn=lambda: metadata(values),
            write_json_fn=_write_json,
            access_evidence=True,
            size_evidence=True,
        )
    assert not calls
    assert snapshot(root) == before


def test_access_only_to_size_profile_refuses_before_fetch(tmp_path: Path) -> None:
    root = tmp_path / "collection"
    values = (b"one", b"two")
    source = metadata(values)
    _publish(root, source, values, access_evidence=True)
    before = snapshot(root)
    calls: list[str] = []
    with pytest.raises(ValueError, match="size evidence schema migration"):
        download_aadr_anno_files(
            root,
            "v66",
            fetch_binary_fn=_record_fetch(calls),
            fetch_release_history_metadata_fn=lambda: source,
            write_json_fn=_write_json,
            access_evidence=True,
            size_evidence=True,
        )
    assert not calls
    assert snapshot(root) == before


def test_same_profile_republication_and_checksum_refusal_preserve_release(
    tmp_path: Path,
) -> None:
    root = tmp_path / "collection"
    values = (b"one", b"two")
    source = metadata(values)
    _publish(root, source, values, access_evidence=True, size_evidence=True)
    before = snapshot(root)
    _publish(root, source, values, access_evidence=True, size_evidence=True)
    assert snapshot(root) == before
    with pytest.raises(ValueError, match="checksum"):
        _publish(
            root, source, (b"ONE", b"two"), access_evidence=True, size_evidence=True
        )
    assert snapshot(root) == before


def test_explicit_zero_is_not_an_unknown_size(tmp_path: Path) -> None:
    values = (b"one", b"two")
    source: Any = metadata(values)
    source["data"][0]["files"][0]["dataFile"]["filesize"] = 0
    root = tmp_path / "collection"
    with pytest.raises(ValueError, match="size"):
        _publish(root, source, values, access_evidence=True, size_evidence=True)
    assert not (root / "v66").exists()


def test_declared_zero_and_nonzero_are_exact_in_new_profile(tmp_path: Path) -> None:
    values = (b"", b"two")
    result = _publish(
        tmp_path / "collection",
        metadata(values),
        values,
        access_evidence=True,
        size_evidence=True,
    )
    manifest = json.loads(result.manifest_path.read_text())
    assert [row["size_evidence"] for row in manifest["anno_files"]] == [
        {"source_status": "declared", "observed_bytes": 0},
        {"source_status": "declared", "observed_bytes": 3},
    ]
    validate_release_manifest_identity(manifest, result.version_dir)


@pytest.mark.parametrize("invalid", [None, "", "f" * 31, 123])
def test_size_profile_requires_source_md5_before_fetch(
    tmp_path: Path, invalid: object
) -> None:
    values = (b"one", b"two")
    source: Any = metadata(values)
    source["data"][0]["files"][0]["dataFile"]["md5"] = invalid
    calls: list[str] = []
    with pytest.raises(ValueError, match="MD5"):
        download_aadr_anno_files(
            tmp_path / "collection",
            "v66",
            fetch_binary_fn=_record_fetch(calls),
            fetch_release_history_metadata_fn=lambda: source,
            write_json_fn=_write_json,
            access_evidence=True,
            size_evidence=True,
        )
    assert not calls


def test_size_profile_requires_access_evidence_before_metadata_fetch(
    tmp_path: Path,
) -> None:
    calls: list[str] = []

    def fetch_metadata() -> dict[str, object]:
        calls.append("metadata")
        return {}

    with pytest.raises(ValueError, match="access evidence"):
        download_aadr_anno_files(
            tmp_path / "collection",
            "v66",
            fetch_binary_fn=lambda url, **kwargs: b"",
            fetch_release_history_metadata_fn=fetch_metadata,
            write_json_fn=lambda path, data: None,
            size_evidence=True,
        )
    assert not calls


def test_size_profile_refuses_callback_mutation_of_manifest(tmp_path: Path) -> None:
    root = tmp_path / "collection"
    values = (b"one", b"two")
    source = metadata(values)
    _publish(root, source, values, access_evidence=True, size_evidence=True)
    before = snapshot(root)

    def mutate(path: Path, value: object) -> None:
        assert isinstance(value, dict)
        value["size_evidence_schema"] = "unrecognized"
        path.write_text(json.dumps(value))

    with pytest.raises(ValueError):
        download_aadr_anno_files(
            root,
            "v66",
            fetch_binary_fn=lambda url, **kwargs: values[
                int(url.rsplit("/", 1)[1]) - 1
            ],
            fetch_release_history_metadata_fn=lambda: source,
            write_json_fn=mutate,
            access_evidence=True,
            size_evidence=True,
        )
    assert snapshot(root) == before
