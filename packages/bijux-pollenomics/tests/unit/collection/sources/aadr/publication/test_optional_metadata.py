"""Unknown source metadata remains distinct from declared empty files."""

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.aadr.download import download_aadr_anno_files
from bijux_pollenomics.collection.sources.aadr.resolution import resolve_aadr_release

from .support import metadata


@pytest.mark.parametrize("absent", [False, True])
def test_resolution_preserves_unknown_size_and_checksum(absent: bool) -> None:
    source: Any = metadata((b"one", b"two"))
    selected = source["data"][0]["files"][0]["dataFile"]
    if absent:
        selected.pop("filesize")
        selected.pop("md5")
    else:
        selected["filesize"] = None
        selected["md5"] = None
    original = deepcopy(source)
    file = resolve_aadr_release("v66", source).anno_files[0]
    assert file.filesize is None
    assert file.md5 is None
    assert source == original


@pytest.mark.parametrize("invalid", [None, "", "f" * 31, 123])
@pytest.mark.parametrize("access_evidence", [False, True])
def test_missing_or_invalid_checksum_refuses_before_binary_fetch(
    tmp_path: Path, invalid: object, access_evidence: bool
) -> None:
    source: Any = metadata((b"one", b"two"))
    source["data"][0]["files"][0]["dataFile"]["md5"] = invalid
    calls: list[str] = []

    def fetch(url: str, **_kwargs: object) -> bytes:
        calls.append(url)
        return b"one"

    with pytest.raises(ValueError, match="MD5"):
        download_aadr_anno_files(
            tmp_path / "collection",
            "v66",
            fetch_binary_fn=fetch,
            fetch_release_history_metadata_fn=lambda: source,
            write_json_fn=lambda path, obj: path.write_text(json.dumps(obj)),
            access_evidence=access_evidence,
        )
    assert not calls
    assert not (tmp_path / "collection").exists()


@pytest.mark.parametrize("access_evidence", [False, True])
def test_declared_zero_is_enforced_without_size_profile(
    tmp_path: Path, access_evidence: bool
) -> None:
    source: Any = metadata((b"one", b"two"))
    source["data"][0]["files"][0]["dataFile"]["filesize"] = 0
    bounds: list[int] = []

    def fetch(_url: str, **kwargs: Any) -> bytes:
        bounds.append(kwargs["max_bytes"])
        return b"one"

    with pytest.raises(ValueError, match="size"):
        download_aadr_anno_files(
            tmp_path / "collection",
            "v66",
            fetch_binary_fn=fetch,
            fetch_release_history_metadata_fn=lambda: source,
            write_json_fn=lambda path, obj: path.write_text(json.dumps(obj)),
            access_evidence=access_evidence,
        )
    assert bounds == [1]
    assert not (tmp_path / "collection" / "v66").exists()


def test_empty_declared_file_keeps_exact_zero(tmp_path: Path) -> None:
    values = (b"", b"two")
    source = metadata(values)
    bounds: list[int] = []

    def fetch(url: str, **kwargs: Any) -> bytes:
        bounds.append(kwargs["max_bytes"])
        return values[int(url.rsplit("/", 1)[1]) - 1]

    result = download_aadr_anno_files(
        tmp_path / "collection",
        "v66",
        fetch_binary_fn=fetch,
        fetch_release_history_metadata_fn=lambda: source,
        write_json_fn=lambda path, obj: path.write_text(json.dumps(obj)),
        access_evidence=True,
    )
    manifest = json.loads(result.manifest_path.read_text())
    assert bounds == [1, 3]
    assert manifest["anno_files"][0]["filesize"] == 0
    assert result.downloaded_files[0].read_bytes() == b""
