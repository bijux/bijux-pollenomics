"""Ambiguous AADR JSON members are refused at the owning boundaries."""

from pathlib import Path
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.sources import aadr
from bijux_pollenomics.collection.sources.aadr.materialization.inputs import (
    load_aadr_release_inputs,
)


@pytest.mark.parametrize(
    "members",
    [
        '"requested_version":"v65","requested_version":"v66"',
        '"requested_version":"v66","requested_version":"v65"',
        '"requested_version":"v66","requested_version":"v66"',
        '"inner":{"restricted":false,"restricted":true}',
        '"inner":{"restricted":true,"restricted":false}',
        '"inner":{"restricted":false,"restricted":false}',
    ],
)
def test_release_input_refuses_duplicate_members_before_panel_access(
    tmp_path: Path, members: str
) -> None:
    data = tmp_path / "data"
    release = data / "aadr/v66"
    release.mkdir(parents=True)
    manifest = release / "release_manifest.json"
    raw = ("{" + members + "}").encode()
    manifest.write_bytes(raw)
    with pytest.raises(ValueError, match="duplicate"):
        load_aadr_release_inputs(data, "v66")
    assert manifest.read_bytes() == raw
    assert sorted(p.name for p in release.iterdir()) == ["release_manifest.json"]


@pytest.mark.parametrize(
    "restricted",
    [
        '"restricted":false,"restricted":true',
        '"restricted":true,"restricted":false',
        '"restricted":false,"restricted":false',
    ],
)
def test_acquisition_refuses_ambiguous_nested_metadata_before_download(
    tmp_path: Path, restricted: str
) -> None:
    raw = (
        '{"data":[{"files":[{'
        + restricted
        + ',"dataFile":{"filename":"v66.1240K.aadr.PUB.anno","id":1,"filesize":1}}]}]}'
    )
    destination = tmp_path / "aadr"
    destination.mkdir()
    sentinel = destination / "existing"
    sentinel.write_bytes(b"unchanged")
    with (
        patch.object(aadr, "fetch_text", return_value=raw),
        patch.object(aadr, "fetch_binary") as binary,
        pytest.raises(ValueError, match="duplicate"),
    ):
        aadr.download_aadr_anno_files(destination, "v66")
    binary.assert_not_called()
    assert sentinel.read_bytes() == b"unchanged"
    assert sorted(p.name for p in destination.iterdir()) == ["existing"]


def test_acquisition_valid_json_remains_accepted() -> None:
    with patch.object(aadr, "fetch_text", return_value='{"data":[]}'):
        assert aadr.fetch_release_history_metadata() == {"data": []}


def test_valid_published_release_loads_then_duplicate_is_refused(
    tmp_path: Path,
) -> None:
    from .materialization.accountability.support import HEADER
    from .publication.support import publish

    row = "\t".join(
        ("sample", "Sweden", "Direct", "100", "10", "110-90 BP", "59", "18", "source")
    )
    content = (HEADER + "\n" + row + "\n").encode()
    data = tmp_path / "data"
    publication = publish(data / "aadr", (content, content))
    valid_bytes = publication.manifest_path.read_bytes()
    assert len(load_aadr_release_inputs(data, "v66").source_tables) == 2
    marker = b'"requested_version": "v66"'
    assert valid_bytes.count(marker) == 1
    duplicate_bytes = valid_bytes.replace(
        marker, marker + b', "requested_version": "v66"'
    )
    publication.manifest_path.write_bytes(duplicate_bytes)
    with pytest.raises(ValueError, match="duplicate"):
        load_aadr_release_inputs(data, "v66")
    assert publication.manifest_path.read_bytes() == duplicate_bytes
    assert all(path.read_bytes() == content for path in publication.downloaded_files)


@pytest.mark.parametrize(
    "raw",
    ['{"restricted":false,"restricted":true}', '{"dataFile":{"id":1,"id":1}}'],
)
def test_selected_entry_refuses_duplicate_before_canonical_evidence(raw: str) -> None:
    from bijux_pollenomics.collection.sources.aadr.access_evidence import (
        access_evidence,
    )

    with pytest.raises(ValueError, match="duplicate"):
        access_evidence(raw)
