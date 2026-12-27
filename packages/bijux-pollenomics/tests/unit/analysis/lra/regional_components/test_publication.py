"""Published closure is deterministic for identical authenticated inputs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.regional_components import (
    bind_regional_component_set,
)

from .support import component_fixture


def test_scientific_identity_ignores_original_product_locator(tmp_path: Path) -> None:
    input_root, items, batch, plan = component_fixture(tmp_path)
    first = bind_regional_component_set(
        items,
        batch,
        plan,
        input_root=input_root,
        destination=tmp_path / "first",
    )
    second = bind_regional_component_set(
        items,
        batch,
        plan,
        input_root=input_root,
        destination=tmp_path / "second",
    )
    assert first.scientific_content_sha256 == second.scientific_content_sha256


def test_grouping_file_and_destination_can_be_independent_siblings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.analysis.lra.regional_components import workflow
    from bijux_pollenomics.analysis.lra.regional_components.publication import (
        publish_regional_component_set,
    )
    from bijux_pollenomics.analysis.lra.regional_components.reading import (
        read_regional_component_set,
    )

    input_root, items, batch, plan = component_fixture(tmp_path)
    grouping = tmp_path / "grouping-peer.json"
    grouping.write_bytes((input_root / "grouping.json").read_bytes())
    original = grouping.read_bytes()

    def publish(*args: Any, **kwargs: Any) -> Any:
        kwargs["grouping_evidence_source"] = grouping
        return publish_regional_component_set(*args, **kwargs)

    monkeypatch.setattr(workflow, "publish_regional_component_set", publish)
    result = bind_regional_component_set(
        items, batch, plan, input_root=input_root, destination=tmp_path / "bundle"
    )
    read_regional_component_set(result.directory)
    assert grouping.read_bytes() == original


def test_partial_child_stream_is_closed_and_never_published(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from collections.abc import Iterator

    from bijux_pollenomics.core.filesystem import BoundedInputTree, OwnedTreeWriter

    input_root, items, batch, plan = component_fixture(tmp_path)
    source = batch.items[0].product
    assert source is not None
    before = {
        p.relative_to(source.directory): p.read_bytes()
        for p in source.directory.rglob("*")
        if p.is_file()
    }
    closed: list[Path] = []
    original_iter = BoundedInputTree.iter_chunks
    original_write = OwnedTreeWriter.write_chunks

    def tracked(tree: BoundedInputTree, path: Path) -> Iterator[bytes]:
        try:
            yield from original_iter(tree, path)
        finally:
            closed.append(path)

    def fail(writer: OwnedTreeWriter, name: str, chunks: Any) -> tuple[str, int]:
        if name.startswith("components/"):
            next(iter(chunks))
            raise OSError("controlled child write failure")
        return original_write(writer, name, chunks)

    monkeypatch.setattr(BoundedInputTree, "iter_chunks", tracked)
    monkeypatch.setattr(OwnedTreeWriter, "write_chunks", fail)
    with pytest.raises(OSError, match="controlled child write failure"):
        bind_regional_component_set(
            items, batch, plan, input_root=input_root, destination=tmp_path / "bundle"
        )
    assert closed
    assert not (tmp_path / "bundle").exists()
    assert {
        p.relative_to(source.directory): p.read_bytes()
        for p in source.directory.rglob("*")
        if p.is_file()
    } == before
    assert list(tmp_path.glob(".bundle.pending-*"))


def test_regional_parent_swap_does_not_write_to_link_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.analysis.lra.regional_components import publication
    from bijux_pollenomics.core.filesystem.owned_writes import _rename_noreplace

    input_root, items, batch, plan = component_fixture(tmp_path)
    parent = tmp_path / "reports"
    parent.mkdir()
    displaced = tmp_path / "displaced"
    outside = tmp_path / "outside"
    outside.mkdir()
    foreign = outside / "evidence"
    foreign.write_bytes(b"foreign")
    source = input_root / "grouping.json"
    before = source.read_bytes()

    def swap(descriptor: int, stage: str, target: str) -> None:
        parent.rename(displaced)
        parent.symlink_to(outside, target_is_directory=True)
        _rename_noreplace(descriptor, stage, target)

    monkeypatch.setattr(publication, "_rename_noreplace", swap)
    with pytest.raises((ValueError, OSError)):
        bind_regional_component_set(
            items, batch, plan, input_root=input_root, destination=parent / "bundle"
        )
    assert source.read_bytes() == before
    assert foreign.read_bytes() == b"foreign"
    assert list(outside.iterdir()) == [foreign]
