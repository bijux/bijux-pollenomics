"""Checksum manifests must unambiguously describe actual published bytes."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics_lra.outputs.checksums import (
    _validate_checksum_tree,
    _write_checksum_manifest,
)


@pytest.mark.parametrize(("data", "bad"), [(b"x", True), (b"", False)])
def test_boolean_size_is_not_an_integer_count(
    tmp_path: Path, data: bytes, bad: bool
) -> None:
    (tmp_path / "value").write_bytes(data)
    manifest = _write_checksum_manifest(tmp_path)
    valid = json.loads(manifest.read_text())
    _validate_checksum_tree(tmp_path)
    valid["value"]["bytes"] = bad
    manifest.write_text(json.dumps(valid))
    with pytest.raises(ValueError, match="byte count is invalid"):
        _validate_checksum_tree(tmp_path)


@pytest.mark.parametrize("numbers", [(1, 999), (999, 1)])
def test_duplicate_nested_byte_keys_are_refused(
    tmp_path: Path, numbers: tuple[int, int]
) -> None:
    (tmp_path / "value").write_bytes(b"x")
    manifest = _write_checksum_manifest(tmp_path)
    valid = json.loads(manifest.read_text())
    digest = valid["value"]["sha256"]
    first, second = numbers
    manifest.write_text(
        f'{{"value": {{"sha256": "{digest}", "bytes": {first}, "bytes": {second}}}}}'
    )
    with pytest.raises(ValueError, match="duplicate keys"):
        _validate_checksum_tree(tmp_path)


def test_wrong_size_and_negative_size_are_refused(tmp_path: Path) -> None:
    (tmp_path / "value").write_bytes(b"x")
    manifest = _write_checksum_manifest(tmp_path)
    valid = json.loads(manifest.read_text())
    for value in (2, -1, 1.0):
        valid["value"]["bytes"] = value
        manifest.write_text(json.dumps(valid))
        with pytest.raises(ValueError, match="checksum"):
            _validate_checksum_tree(tmp_path)


def test_duplicate_file_entry_is_refused(tmp_path: Path) -> None:
    (tmp_path / "value").write_bytes(b"x")
    manifest = _write_checksum_manifest(tmp_path)
    entry = json.dumps(json.loads(manifest.read_text())["value"])
    manifest.write_text(f'{{"value": {entry}, "value": {entry}}}')
    with pytest.raises(ValueError, match="duplicate keys"):
        _validate_checksum_tree(tmp_path)


def test_nested_manifest_is_optional_but_checked_when_present(tmp_path: Path) -> None:
    child = tmp_path / "child"
    child.mkdir()
    (child / "value").write_bytes(b"x")
    _write_checksum_manifest(tmp_path)
    _validate_checksum_tree(tmp_path)
    nested = _write_checksum_manifest(child)
    _validate_checksum_tree(tmp_path)
    nested.write_text('{"value": {"bytes": 1, "bytes": 1}}')
    with pytest.raises(ValueError, match="duplicate keys"):
        _validate_checksum_tree(tmp_path)


def test_linked_member_is_refused_before_hashing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_lra.outputs import checksums

    root = tmp_path / "bundle"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.write_bytes(b"external evidence")
    (root / "linked").symlink_to(outside)
    calls: list[Path] = []

    def forbidden_hash(path: Path) -> str:
        calls.append(path)
        raise AssertionError("linked tree must be refused before hashing")

    monkeypatch.setattr(checksums, "sha256_file", forbidden_hash)
    with pytest.raises(ValueError, match="symbolic link"):
        _write_checksum_manifest(root)
    assert calls == []
    assert outside.read_bytes() == b"external evidence"
    assert not (root / "checksums.json").exists()
    with pytest.raises(ValueError, match="symbolic link"):
        _validate_checksum_tree(root)
