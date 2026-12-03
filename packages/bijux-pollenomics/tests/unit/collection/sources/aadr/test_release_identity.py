"""Native release identity must survive resolution before transport or output."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.sources import aadr


def metadata(
    file_id: object, *, filename: str = "v66.HO.aadr.PUB.anno"
) -> dict[str, Any]:
    return {"data": [{"files": [{"dataFile": {"filename": filename, "id": file_id}}]}]}


@pytest.mark.parametrize(
    "value", [True, False, 1.9, 1.0, None, [], {}, "1.9", "+1", " 1", "١"]
)
def test_native_file_identity_never_uses_lossy_integer_coercion(value: object) -> None:
    with pytest.raises(ValueError, match="file.*id|identity"):
        aadr.resolve_aadr_release("v66", metadata(value))


@pytest.mark.parametrize("value", [1, 9007199254740993, "9007199254740993", "00012"])
def test_exact_integer_ids_retain_original_source_metadata(value: int | str) -> None:
    source = metadata(value)
    original = deepcopy(source)
    resolution = aadr.resolve_aadr_release("v66", source)
    assert resolution.anno_files[0].file_id == int(value)
    assert type(resolution.anno_files[0].file_id) is int
    assert resolution.dataset_version == original["data"][0]
    assert source == original


@pytest.mark.parametrize(
    "version",
    [
        "../escaped",
        "absolute-release",
        "v66/nested",
        "v66\\nested",
        ".",
        "..",
        "",
        " v66",
        "v66\x00",
        None,
    ],
)
def test_release_component_refuses_before_transport_and_directory_creation(
    tmp_path: Path, version: object
) -> None:
    destination = tmp_path / "downloads"
    if version == "absolute-release":
        version = str(tmp_path / "escaped")
    with (
        patch.object(
            aadr, "fetch_release_history_metadata", return_value={"data": []}
        ) as fetch,
        patch.object(aadr, "fetch_binary") as binary,
        pytest.raises(ValueError, match="version|release"),
    ):
        aadr.download_aadr_anno_files(destination, cast(str, version))
    fetch.assert_not_called()
    binary.assert_not_called()
    assert list(tmp_path.iterdir()) == []


def test_unresolved_release_does_not_create_an_output_directory(tmp_path: Path) -> None:
    with (
        patch.object(aadr, "fetch_release_history_metadata", return_value={"data": []}),
        pytest.raises(ValueError, match="No public"),
    ):
        aadr.download_aadr_anno_files(tmp_path / "downloads", "v66")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "filename",
    [
        "v66.HO.aadr/../../foreign.anno",
        "v66.HO.aadr\\foreign.anno",
        "v66.HO.aadr\x00.anno",
    ],
)
def test_selected_source_filename_is_a_literal_flat_member(
    tmp_path: Path, filename: str
) -> None:
    with (
        patch.object(
            aadr,
            "fetch_release_history_metadata",
            return_value=metadata(12, filename=filename),
        ),
        patch.object(aadr, "fetch_binary", return_value=b"abc") as binary,
        pytest.raises(ValueError, match="filename|member"),
    ):
        aadr.download_aadr_anno_files(tmp_path / "downloads", "v66")
    binary.assert_not_called()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("status", [True, None, 1, "true"])
@pytest.mark.parametrize("prior_output", [False, True])
def test_restricted_or_malformed_selected_file_refuses_before_download(
    tmp_path: Path, status: object, prior_output: bool
) -> None:
    source = metadata(12)
    source["data"][0]["files"][0]["restricted"] = status
    original = deepcopy(source)
    existing = tmp_path / "downloads" / "v66"
    sentinel = existing / "existing.txt"
    if prior_output:
        existing.mkdir(parents=True)
        sentinel.write_text("preserve", encoding="utf-8")
    with (
        patch.object(aadr, "fetch_release_history_metadata", return_value=source),
        patch.object(aadr, "fetch_binary", return_value=b"abc") as binary,
        pytest.raises(ValueError, match="restricted|restriction"),
    ):
        aadr.download_aadr_anno_files(tmp_path / "downloads", "v66")
    binary.assert_not_called()
    if prior_output:
        assert sentinel.read_text(encoding="utf-8") == "preserve"
    else:
        assert not (tmp_path / "downloads").exists()
    assert source == original


@pytest.mark.parametrize("status_present", [False, True])
def test_absent_and_false_restriction_status_remain_distinct_in_source(
    status_present: bool,
) -> None:
    source = metadata(12)
    if status_present:
        source["data"][0]["files"][0]["restricted"] = False
    original = deepcopy(source)
    resolution = aadr.resolve_aadr_release("v66", source)
    assert resolution.dataset_version == original["data"][0]
    assert source == original
    files = resolution.dataset_version["files"]
    assert isinstance(files, list)
    entry = files[0]
    assert isinstance(entry, dict)
    assert ("restricted" in entry) is status_present
    if status_present:
        assert entry["restricted"] is False


def test_restricted_selected_edition_cannot_fall_back_to_older_version() -> None:
    source = metadata(12)
    source["data"][0]["files"][0]["restricted"] = True
    source["data"].append(metadata(13)["data"][0])
    with pytest.raises(ValueError, match="restricted"):
        aadr.resolve_aadr_release("v66", source)


def test_restriction_of_unrelated_file_does_not_block_selected_file() -> None:
    source = metadata(12)
    source["data"][0]["files"].append(
        {"restricted": True, "dataFile": {"filename": "v65.HO.aadr.PUB.anno", "id": 13}}
    )
    assert aadr.resolve_aadr_release("v66", source).anno_files[0].file_id == 12


@pytest.mark.parametrize("filename", [" v66.HO.aadr.PUB.anno", "v66.HO.aadr.PUB.anno "])
def test_selected_filename_whitespace_refuses_before_download(
    tmp_path: Path, filename: str
) -> None:
    source = metadata(12, filename=filename)
    original = deepcopy(source)
    with (
        patch.object(aadr, "fetch_release_history_metadata", return_value=source),
        patch.object(aadr, "fetch_binary", return_value=b"abc") as binary,
        pytest.raises(ValueError, match="filename|member"),
    ):
        aadr.download_aadr_anno_files(tmp_path / "downloads", "v66")
    binary.assert_not_called()
    assert list(tmp_path.iterdir()) == []
    assert source == original


def test_one_native_file_cannot_impersonate_two_dataset_panels(tmp_path: Path) -> None:
    source = metadata(12)
    source["data"][0]["files"].append(
        {"dataFile": {"filename": "v66.1240K.aadr.PUB.anno", "id": 12}}
    )
    with (
        patch.object(aadr, "fetch_release_history_metadata", return_value=source),
        patch.object(aadr, "fetch_binary", return_value=b"abc") as binary,
        pytest.raises(ValueError, match="duplicate.*file|identity"),
    ):
        aadr.download_aadr_anno_files(tmp_path / "downloads", "v66")
    binary.assert_not_called()
    assert list(tmp_path.iterdir()) == []


def test_requested_edition_is_not_replaced_by_newer_prefixed_edition() -> None:
    newer = metadata(101, filename="v66.p1_HO.aadr.PUB.anno")["data"][0]
    original = metadata(102, filename="v66.HO.aadr.PUB.anno")["data"][0]
    source = {"data": [newer, original]}
    result = aadr.resolve_aadr_release("v66", source)
    assert result.dataset_version == original
    assert result.anno_files[0].file_id == 102
    assert aadr.resolve_aadr_release("v66.p1", source).anno_files[0].file_id == 101


def test_other_edition_restriction_does_not_hide_requested_release() -> None:
    newer = metadata(101, filename="v66.p1_HO.aadr.PUB.anno")["data"][0]
    newer["files"][0]["restricted"] = True
    original = metadata(102, filename="v66.HO.aadr.PUB.anno")["data"][0]
    source = {"data": [newer, original]}
    assert aadr.resolve_aadr_release("v66", source).anno_files[0].file_id == 102
    with pytest.raises(ValueError, match="restricted"):
        aadr.resolve_aadr_release("v66.p1", source)


def test_whitespace_on_other_edition_does_not_hide_requested_release() -> None:
    newer = metadata(101, filename=" v66.p1_HO.aadr.PUB.anno ")["data"][0]
    original = metadata(102, filename="v66.HO.aadr.PUB.anno")["data"][0]
    source = {"data": [newer, original]}
    assert aadr.resolve_aadr_release("v66", source).anno_files[0].file_id == 102
    with pytest.raises(ValueError, match="filename|member"):
        aadr.resolve_aadr_release("v66.p1", source)


def test_unknown_edition_does_not_resolve_another_edition() -> None:
    source = metadata(101, filename="v66.p1_HO.aadr.PUB.anno")
    with pytest.raises(ValueError, match="No public"):
        aadr.resolve_aadr_release("v66", source)


@pytest.mark.parametrize(
    ("version", "filename", "expected"),
    [
        ("v66", "v66.HO.aadr.PUB.anno", True),
        ("V66", "v66.1240K.aadr.PUB.anno", True),
        ("v62.0", "v62.0_HO_public.anno", True),
        ("v66.p1", "v66.p1_1240K.aadr.PUB.anno", True),
        ("v66", "v66.p1_HO.aadr.PUB.anno", False),
        ("v66", "v66.1_HO.aadr.PUB.anno", False),
        ("v66", "v66.other_HO.aadr.PUB.anno", False),
    ],
)
def test_filename_requires_exact_edition_before_native_panel(
    version: str, filename: str, expected: bool
) -> None:
    assert (
        aadr.is_requested_anno_filename(filename=filename, version=version) is expected
    )
