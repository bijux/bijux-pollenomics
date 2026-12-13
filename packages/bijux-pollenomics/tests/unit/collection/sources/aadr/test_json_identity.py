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


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_acquisition_rejects_nonfinite_json(literal: str) -> None:
    with (
        patch.object(
            aadr, "fetch_text", return_value='{"data":[],"extra":' + literal + "}"
        ),
        pytest.raises(ValueError, match="Out of range"),
    ):
        aadr.fetch_release_history_metadata()


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_release_input_rejects_nonfinite_json(tmp_path: Path, literal: str) -> None:
    release = tmp_path / "data/aadr/v66"
    release.mkdir(parents=True)
    path = release / "release_manifest.json"
    raw = ('{"requested_version":"v66","extra":' + literal + "}").encode()
    path.write_bytes(raw)
    with pytest.raises(ValueError, match="Out of range"):
        load_aadr_release_inputs(tmp_path / "data", "v66")
    assert path.read_bytes() == raw


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_selected_entry_rejects_nonfinite_json(literal: str) -> None:
    from bijux_pollenomics.collection.sources.aadr.access_evidence import (
        access_evidence,
    )

    with pytest.raises(ValueError, match="Out of range"):
        access_evidence('{"restricted":false,"extra":' + literal + "}")


def test_required_json_admission_refuses_ambiguous_and_nonfinite(
    tmp_path: Path,
) -> None:
    """Exercise all owning boundaries before any release or source mutation."""
    from bijux_pollenomics.collection.sources.aadr.access_evidence import (
        access_evidence,
    )

    release = tmp_path / "data/aadr/v66"
    release.mkdir(parents=True)
    manifest = release / "release_manifest.json"
    for raw in (
        '{"requested_version":"v66","requested_version":"v66"}',
        '{"nested":{"restricted":false,"restricted":true}}',
        '{"extra":1e999}',
    ):
        manifest.write_text(raw, encoding="utf-8")
        with pytest.raises(ValueError):
            load_aadr_release_inputs(tmp_path / "data", "v66")
        assert manifest.read_text(encoding="utf-8") == raw
    for raw in (
        '{"data":[],"data":[]}',
        '{"data":[{"restricted":false,"restricted":true}]}',
        '{"data":[],"extra":NaN}',
    ):
        with (
            patch.object(aadr, "fetch_text", return_value=raw),
            patch.object(aadr, "fetch_binary") as binary,
        ):
            with pytest.raises(ValueError):
                aadr.download_aadr_anno_files(tmp_path / "output", "v66")
            binary.assert_not_called()
        assert not (tmp_path / "output").exists()
    for raw in ('{"nested":{"id":1,"id":1}}', '{"extra":Infinity}'):
        with pytest.raises(ValueError):
            access_evidence(raw)
    with patch.object(aadr, "fetch_text", return_value='{"data":[]}'):
        assert aadr.fetch_release_history_metadata() == {"data": []}
