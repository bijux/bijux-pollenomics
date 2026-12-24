"""Ordinary numerical bundles publish whole trees without replacing a destination."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
    run_lra,
    run_lra_series,
)
from bijux_pollenomics_lra.outputs import atomic, serialization
from bijux_pollenomics_lra.outputs.checksums import _write_checksum_manifest
from bijux_pollenomics_lra.resources.examples import load_love_example


@pytest.fixture(scope="module")
def results() -> dict[str, Any]:
    local, regional, data, rings = load_love_example()
    config = LRAConfig(
        RevealsConfig("lake", 300, iterations=2, stochastic=False, retain_samples=True),
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            2,
            repeats=2,
            stochastic=False,
            retain_samples=True,
            analytical_cover_policy="source-raw",
        ),
        seed=42,
    )
    paired = run_lra(local, regional.iloc[:1], data["ppes"], rings.iloc[8:10], config)
    series = run_lra_series(
        local, regional.iloc[:1], data["ppes"], rings.iloc[8:10], config
    )
    return {
        "reveals": paired.regional,
        "love": paired.local,
        "paired": paired,
        "series": series,
    }


@pytest.mark.parametrize("kind", ["reveals", "love", "paired", "series"])
def test_failed_build_preserves_stage_and_valid_retry_succeeds(
    kind: str, results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / kind
    with monkeypatch.context() as patch:
        patch.setattr(
            serialization,
            "_write_checksum_manifest",
            lambda path: (_ for _ in ()).throw(OSError("synthetic write failure")),
        )
        with pytest.raises(OSError, match="synthetic"):
            results[kind].write(destination)
    assert not destination.exists()
    retained = list(tmp_path.glob(f".{kind}.staging-*"))
    assert len(retained) == 1
    assert any(retained[0].iterdir())
    results[kind].write(destination)
    assert (destination / "checksums.json").is_file()
    assert retained[0].is_dir()


@pytest.mark.parametrize("kind", ["reveals", "love", "paired", "series"])
def test_competing_destination_at_commit_is_preserved(
    kind: str, results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / kind
    original = atomic._rename_no_replace

    def competing(source: Path, target: Path) -> None:
        target.mkdir()
        (target / "sentinel").write_text("other writer")
        original(source, target)

    monkeypatch.setattr(atomic, "_rename_no_replace", competing)
    with pytest.raises(FileExistsError):
        results[kind].write(destination)
    assert (destination / "sentinel").read_text() == "other writer"
    assert len(list(tmp_path.glob(f".{kind}.staging-*"))) == 1


@pytest.mark.parametrize("kind", ["reveals", "love", "paired", "series"])
@pytest.mark.parametrize("existing", ["file", "empty-directory", "dangling-symlink"])
def test_every_existing_destination_is_preserved(
    kind: str, existing: str, results: dict[str, Any], tmp_path: Path
) -> None:
    destination = tmp_path / kind
    if existing == "file":
        destination.write_text("sentinel")
    elif existing == "empty-directory":
        destination.mkdir()
    else:
        destination.symlink_to(tmp_path / "missing")
    with pytest.raises(FileExistsError):
        results[kind].write(destination)
    if existing == "file":
        assert destination.read_text() == "sentinel"
    elif existing == "empty-directory":
        assert not list(destination.iterdir())
    else:
        assert destination.is_symlink()


def test_checksum_validation_detects_changed_staged_file(
    results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def checksum_then_change(directory: Path) -> Path:
        output = _write_checksum_manifest(directory)
        (directory / "reconstruction.csv").write_text("corrupted")
        return output

    monkeypatch.setattr(serialization, "_write_checksum_manifest", checksum_then_change)
    with pytest.raises(ValueError, match="checksum"):
        results["reveals"].write(tmp_path / "changed")
    assert not (tmp_path / "changed").exists()


def test_invalid_inventory_size_refuses_real_result_publication(
    results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def invalid_inventory(directory: Path) -> Path:
        manifest = _write_checksum_manifest(directory)
        payload = json.loads(manifest.read_text())
        payload[next(iter(payload))]["bytes"] = True
        manifest.write_text(json.dumps(payload))
        return manifest

    monkeypatch.setattr(serialization, "_write_checksum_manifest", invalid_inventory)
    destination = tmp_path / "invalid-inventory"
    with pytest.raises(ValueError, match="byte count is invalid"):
        results["reveals"].write(destination)
    assert not destination.exists()


def test_paired_result_requires_child_inventory(
    results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def remove_child_manifest(directory: Path) -> Path:
        manifest = _write_checksum_manifest(directory)
        child = directory / "regional_reveals" / "checksums.json"
        if child.is_file():
            child.unlink()
        return manifest

    monkeypatch.setattr(
        serialization, "_write_checksum_manifest", remove_child_manifest
    )
    destination = tmp_path / "missing-child-inventory"
    with pytest.raises(ValueError, match="missing required"):
        results["paired"].write(destination)
    assert not destination.exists()


def test_missing_required_member_is_not_published(
    results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def omit_then_checksum(directory: Path) -> Path:
        (directory / "reconstruction.csv").unlink()
        return _write_checksum_manifest(directory)

    monkeypatch.setattr(serialization, "_write_checksum_manifest", omit_then_checksum)
    with pytest.raises(ValueError, match="missing required"):
        results["reveals"].write(tmp_path / "missing")
    assert not (tmp_path / "missing").exists()


def test_unsupported_platform_refuses_without_publishing(
    results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(atomic, "_platform", lambda: "unsupported")
    with pytest.raises(OSError, match="unavailable"):
        results["reveals"].write(tmp_path / "unsupported")
    assert not (tmp_path / "unsupported").exists()
    assert len(list(tmp_path.glob(".unsupported.staging-*"))) == 1


def test_substituted_staging_directory_is_not_removed(tmp_path: Path) -> None:
    def substitute(bundle: Path) -> None:
        stage = bundle
        stage.rename(tmp_path / "displaced-stage")
        stage.mkdir()
        (stage / "sentinel").write_text("not owned")
        raise RuntimeError("synthetic failure")

    with pytest.raises(RuntimeError, match="synthetic"):
        atomic.publish_bundle(tmp_path / "target", substitute, lambda _: None)
    replacement = next(tmp_path.glob(".target.staging-*"))
    assert (replacement / "sentinel").read_text() == "not owned"


def test_competing_writers_publish_exactly_one_bundle(
    results: dict[str, Any], tmp_path: Path
) -> None:
    destination = tmp_path / "contended"

    def write() -> str:
        try:
            results["reveals"].write(destination)
            return "published"
        except FileExistsError:
            return "exists"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: write(), range(2)))
    assert sorted(outcomes) == ["exists", "published"]
    assert (destination / "checksums.json").is_file()
    for stage in tmp_path.glob(".contended.staging-*"):
        assert (stage / "checksums.json").is_file()


def test_omitted_samples_are_refused_even_when_checksum_is_consistent(
    results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def omit_samples(directory: Path) -> Path:
        (directory / "monte_carlo_samples.npz").unlink()
        return _write_checksum_manifest(directory)

    monkeypatch.setattr(serialization, "_write_checksum_manifest", omit_samples)
    with pytest.raises(ValueError, match="retained-sample"):
        results["reveals"].write(tmp_path / "omitted-samples")
    assert not (tmp_path / "omitted-samples").exists()


def test_omitted_series_entry_is_refused_even_with_valid_checksum(
    results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def omit_entry(directory: Path) -> Path:
        if directory.name.startswith(".omitted-entry.staging-"):
            (directory / "series_index.json").write_text("[]\n")
        return _write_checksum_manifest(directory)

    monkeypatch.setattr(serialization, "_write_checksum_manifest", omit_entry)
    with pytest.raises(ValueError, match="series index differs"):
        results["series"].write(tmp_path / "omitted-entry")
    assert not (tmp_path / "omitted-entry").exists()


def test_substituted_bundle_is_neither_published_nor_removed(tmp_path: Path) -> None:
    def build(bundle: Path) -> None:
        (bundle / "owned").write_text("original")

    def substitute(bundle: Path) -> None:
        bundle.rename(tmp_path / "displaced-bundle")
        bundle.mkdir()
        (bundle / "sentinel").write_text("not owned")

    destination = tmp_path / "target"
    with pytest.raises(RuntimeError, match="ownership changed"):
        atomic.publish_bundle(destination, build, substitute)
    assert not destination.exists()
    replacement = next(tmp_path.glob(".target.staging-*"))
    assert (replacement / "sentinel").read_text() == "not owned"


def test_unrelated_stage_entry_survives_builder_failure(tmp_path: Path) -> None:
    def inject(bundle: Path) -> None:
        (bundle / "sentinel").write_text("not ours")
        raise RuntimeError("synthetic failure")

    with pytest.raises(RuntimeError, match="synthetic failure"):
        atomic.publish_bundle(tmp_path / "target", inject, lambda _: None)
    retained = next(tmp_path.glob(".target.staging-*"))
    assert (retained / "sentinel").read_text() == "not ours"
    assert not (tmp_path / "target").exists()


def test_stage_substitution_after_validation_is_not_published(tmp_path: Path) -> None:
    def build(bundle: Path) -> None:
        (bundle / "owned").write_text("original")

    def substitute(bundle: Path) -> None:
        stage = bundle
        stage.rename(tmp_path / "displaced-stage")
        stage.mkdir()
        (stage / "sentinel").write_text("not ours")

    with pytest.raises(RuntimeError, match="ownership changed"):
        atomic.publish_bundle(tmp_path / "target", build, substitute)
    assert not (tmp_path / "target").exists()
    replacement = next(tmp_path.glob(".target.staging-*"))
    assert (replacement / "sentinel").read_text() == "not ours"


def test_postcommit_cleanup_failure_does_not_report_publication_failure(
    results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = Path.rmdir

    def refuse_stage_removal(path: Path) -> None:
        if path.name.startswith(".target.staging-"):
            raise OSError("cleanup denied")
        original(path)

    monkeypatch.setattr(Path, "rmdir", refuse_stage_removal)
    destination = results["reveals"].write(tmp_path / "target")
    assert (destination / "checksums.json").is_file()
    assert not list(tmp_path.glob(".target.staging-*"))


def test_repointed_parent_symlink_returns_actual_published_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(first, target_is_directory=True)
    original = atomic._rename_no_replace

    def repoint(source: Path, target: Path) -> None:
        alias.unlink()
        alias.symlink_to(second, target_is_directory=True)
        original(source, target)

    monkeypatch.setattr(atomic, "_rename_no_replace", repoint)

    def build(bundle: Path) -> None:
        (bundle / "sentinel").write_text("published")

    actual = atomic.publish_bundle(alias / "target", build, lambda _: None)
    assert actual == first / "target"
    assert (actual / "sentinel").read_text() == "published"
    assert not (second / "target").exists()


def test_cross_device_commit_error_preserves_stage_and_destination(
    results: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import errno

    def fail(source: Path, target: Path) -> None:
        raise OSError(errno.EXDEV, "cross-device rename refused")

    monkeypatch.setattr(atomic, "_rename_no_replace", fail)
    with pytest.raises(OSError) as error:
        results["reveals"].write(tmp_path / "cross-device")
    assert error.value.errno == errno.EXDEV
    assert not (tmp_path / "cross-device").exists()
    assert (next(tmp_path.glob(".cross-device.staging-*")) / "checksums.json").is_file()


@pytest.mark.parametrize("platform_name", ["darwin", "linux"])
def test_no_replace_syscall_reports_existing_destination(
    platform_name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import ctypes
    import errno

    class Rename:
        argtypes: object
        restype: object

        def __call__(self, *args: object) -> int:
            ctypes.set_errno(errno.EEXIST)
            return -1

    class Library:
        renamex_np = Rename()
        renameat2 = Rename()

    monkeypatch.setattr(atomic, "_platform", lambda: platform_name)
    monkeypatch.setattr(ctypes, "CDLL", lambda *args, **kwargs: Library())
    with pytest.raises(FileExistsError):
        atomic._rename_no_replace(tmp_path / "source", tmp_path / "target")


def test_windows_no_replace_conflict_preserves_error_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    def conflict(source: Path, destination: Path) -> None:
        raise FileExistsError("native conflict")

    monkeypatch.setattr(atomic, "_platform", lambda: "win32")
    monkeypatch.setattr(os, "rename", conflict)
    with pytest.raises(FileExistsError, match="existing bundle"):
        atomic._rename_no_replace(tmp_path / "source", tmp_path / "destination")
