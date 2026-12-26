"""Private source products are confined and never overwrite earlier output."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.swedish_recent_ages.delivery import (
    public_responses,
    publish_bundle,
)


def test_private_bundle_is_atomic_confined_and_non_overwriting(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    output = artifacts / "recent-review"
    publish_bundle(
        tmp_path, output, {"manifest.json": b"{}\n", "recent-extension.csv": b"x\n"}
    )
    assert (output / "manifest.json").read_bytes() == b"{}\n"
    assert (output.stat().st_mode & 0o777) == 0o700
    assert ((output / "manifest.json").stat().st_mode & 0o777) == 0o600
    with pytest.raises(FileExistsError):
        publish_bundle(tmp_path, output, {"manifest.json": b"replacement"})
    assert (output / "manifest.json").read_bytes() == b"{}\n"
    with pytest.raises(ValueError, match="inside repository artifacts"):
        publish_bundle(tmp_path, tmp_path / "outside", {"manifest.json": b"{}"})
    with pytest.raises(ValueError, match="names and bytes"):
        publish_bundle(tmp_path, artifacts / "other", {"../outside": b"wrong"})


def test_public_capture_names_do_not_alias_native_identities(tmp_path: Path) -> None:
    (tmp_path / "12.json").write_bytes(b"source")
    assert public_responses(tmp_path) == {12: b"source"}
    (tmp_path / "012.json").write_bytes(b"ambiguous")
    with pytest.raises(ValueError, match="not canonical"):
        public_responses(tmp_path)
