"""Heterogeneous component execution remains distinct from aggregation."""

from __future__ import annotations

import json
from pathlib import Path
import shutil

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.regional_components import (
    bind_regional_component_set,
    read_regional_component_set,
)

from .support import component_fixture


def test_complete_component_set_copies_children_without_aggregation(
    tmp_path: Path,
) -> None:
    input_root, items, batch, plan = component_fixture(tmp_path)
    product = bind_regional_component_set(
        items,
        batch,
        plan,
        input_root=input_root,
        destination=tmp_path / "bundle",
    )
    reopened = read_regional_component_set(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    manifest = json.loads((product.directory / "manifest.json").read_text())
    rows = [
        json.loads(line)
        for line in (product.directory / "components.jsonl").read_text().splitlines()
    ]
    assert reopened.component_execution_status == "complete"
    assert [row["geometry"]["diameter_m"] for row in rows] == [300.0, 400.0]
    assert [row["site_id"] for row in rows] == ["site-1", "site-2"]
    assert all((product.directory / row["product_path"]).is_dir() for row in rows)
    assert manifest["aggregation_performed"] is False
    assert manifest["aggregation_profile"] is None
    assert manifest["regional_estimate"] is None
    assert manifest["regional_uncertainty"] is None
    assert manifest["publication_profile"] is None


def test_partial_component_set_preserves_refusal_denominator(tmp_path: Path) -> None:
    input_root, items, batch, plan = component_fixture(
        tmp_path, second_status="refused"
    )
    product = bind_regional_component_set(
        items,
        batch,
        plan,
        input_root=input_root,
        destination=tmp_path / "bundle",
    )
    assert product.component_execution_status == "partial"
    assert product.counts["completed"] == 1
    assert product.counts["refused"] == 1
    read_regional_component_set(product.directory)


def test_order_and_external_batch_pin_are_enforced(tmp_path: Path) -> None:
    input_root, items, batch, plan = component_fixture(tmp_path)
    with pytest.raises(LRARefusal) as error:
        bind_regional_component_set(
            tuple(reversed(items)),
            batch,
            plan,
            input_root=input_root,
            destination=tmp_path / "bundle",
        )
    assert error.value.reason_code == "regional_component_item_order_mismatch"


def test_component_destination_alias_and_dangling_link_refuse_before_write(
    tmp_path: Path,
) -> None:
    input_root, items, batch, plan = component_fixture(tmp_path)
    before = {
        path: path.read_bytes() for path in input_root.rglob("*") if path.is_file()
    }
    alias = tmp_path / "uncreated" / ".." / input_root.name / "bundle"
    dangling = tmp_path / "dangling"
    dangling.symlink_to(tmp_path / "absent")
    for destination in (alias, dangling / "bundle"):
        with pytest.raises(LRARefusal) as error:
            bind_regional_component_set(
                items, batch, plan, input_root=input_root, destination=destination
            )
        assert error.value.reason_code == "unsafe_regional_component_path"
    assert {path: path.read_bytes() for path in before} == before
    assert not (input_root / "bundle").exists()
    assert not (tmp_path / "absent").exists()


def test_current_and_legacy_producer_rosters_are_readable() -> None:
    from bijux_pollenomics.analysis.lra.regional_components.publication import (
        bundle_producer_identity,
    )
    from bijux_pollenomics.analysis.lra.regional_components.reading import (
        _producer_identity,
    )

    current = bundle_producer_identity()
    files = current["files"]
    assert isinstance(files, dict)
    assert "ownership.py" in files
    _producer_identity(current)
    previous_files = {
        key: value
        for key, value in files.items()
        if not key.startswith("core/filesystem/")
    }
    previous = {"host_version": current["host_version"], "files": previous_files}
    _producer_identity(previous)
    legacy = {
        "host_version": current["host_version"],
        "files": {
            key: value for key, value in previous_files.items() if key != "ownership.py"
        },
    }
    _producer_identity(legacy)
    incomplete_files = dict(files)
    del incomplete_files["core/filesystem/anchors.py"]
    incomplete = {"host_version": current["host_version"], "files": incomplete_files}
    with pytest.raises(ValueError):
        _producer_identity(incomplete)


@pytest.mark.parametrize(
    "name", ["anchors.py", "namespaces.py", "owned_writes.py", "regular_inputs.py"]
)
def test_publication_refuses_changed_custody_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    from bijux_pollenomics.analysis.lra.regional_components import publication
    from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

    input_root, items, batch, plan = component_fixture(tmp_path)
    before = {
        path: path.read_bytes() for path in input_root.rglob("*") if path.is_file()
    }
    original = Path(publication.__file__).parent
    mirror = tmp_path / "identity-source" / "bijux_pollenomics"
    regional = mirror / "analysis" / "lra" / "regional_components"
    regional.mkdir(parents=True)
    for path in original.glob("*.py"):
        shutil.copy2(path, regional / path.name)
    for filename in ("api.py", "ownership.py"):
        shutil.copy2(original.parent / filename, regional.parent / filename)
    source_filesystem = original.parent.parent.parent / "core" / "filesystem"
    filesystem = mirror / "core" / "filesystem"
    filesystem.mkdir(parents=True)
    for filename in (
        "anchors.py",
        "namespaces.py",
        "owned_writes.py",
        "regular_inputs.py",
    ):
        shutil.copy2(source_filesystem / filename, filesystem / filename)
    monkeypatch.setattr(publication, "__file__", str(regional / "publication.py"))
    write = OwnedTreeWriter.write_bytes

    def mutate_owner(writer: OwnedTreeWriter, relative: str, content: bytes) -> None:
        write(writer, relative, content)
        if relative == "plan.json":
            path = filesystem / name
            path.write_bytes(path.read_bytes() + b"\n# changed source\n")

    monkeypatch.setattr(OwnedTreeWriter, "write_bytes", mutate_owner)
    with pytest.raises(ValueError, match="producer changed"):
        bind_regional_component_set(
            items, batch, plan, input_root=input_root, destination=tmp_path / "bundle"
        )
    assert not (tmp_path / "bundle").exists()
    assert {path: path.read_bytes() for path in before} == before
