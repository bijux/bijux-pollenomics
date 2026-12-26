"""Coverage diagrams retain membership distinctions and validate input bytes."""

import hashlib
import json
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.coverage import (
    coverage,
    write_flow,
)
from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    reconcile_register,
)
from bijux_pollenomics_dev.source_completion.swedish_register.parquet import (
    write_register,
)


def register_file(root: Path) -> Path:
    (root / "artifacts").mkdir()
    register = reconcile_register(
        [
            {"site_id": "s1", "source_site_id": 1, "country_code": "SE"},
            {"site_id": "s2", "source_site_id": 2, "country_code": "UNASSIGNED"},
        ],
        [{"site_id": "s2", "collection_unit_id": "u", "country_code": "UNASSIGNED"}],
        [],
        [],
        [],
        {2},
    )
    path = root / "artifacts/register.parquet"
    write_register(
        register,
        repository=root,
        output=path,
        source_snapshot="snapshot",
        relational_manifest_sha256="a" * 64,
        screen_sha256="c" * 64,
        query_sha256="b" * 64,
        query_captured_at="2026-10-01T00:00:00Z",
    )
    return path


def test_flow_uses_unioned_sites_and_preserves_unassigned(tmp_path: Path) -> None:
    source = register_file(tmp_path)
    summary = coverage(pq.read_table(source))
    assert summary["query_sites"] == 1
    assert summary["assigned_sweden_sites"] == 1
    assert summary["totals"]["site"] == 2
    assert summary["countries"]["UNASSIGNED"]["collection_unit"] == 1
    output = tmp_path / "artifacts/coverage-flow.svg"
    write_flow(
        tmp_path, source, hashlib.sha256(source.read_bytes()).hexdigest(), output
    )
    svg = ET.fromstring(output.read_bytes())
    metadata_element = svg.find("{http://www.w3.org/2000/svg}metadata")
    assert metadata_element is not None and metadata_element.text is not None
    metadata = json.loads(metadata_element.text)
    assert (
        metadata["register_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    )
    text = " ".join(element.text or "" for element in svg.iter())
    assert "Union: 2 sites" in text
    assert "UNASSIGNED: 1 / 1 / 0 / 0" in text
    assert "not LRA readiness or a national census" in text


def test_flow_rejects_wrong_hash_and_changed_owner(tmp_path: Path) -> None:
    source = register_file(tmp_path)
    output = tmp_path / "artifacts/coverage-flow.svg"
    with pytest.raises(ValueError, match="expected identity"):
        write_flow(tmp_path, source, "0" * 64, output)
    assert not output.exists()
    table = pq.read_table(source)
    rows = table.to_pylist()
    rows[-1]["site_id"] = "missing"
    with pytest.raises(ValueError, match="site membership"):
        coverage(pa.Table.from_pylist(rows, schema=table.schema))


def test_flow_rejects_duplicate_entity(tmp_path: Path) -> None:
    source = register_file(tmp_path)
    table = pq.read_table(source)
    rows = table.to_pylist()
    rows.append(rows[0])
    with pytest.raises(ValueError, match="duplicate"):
        coverage(pa.Table.from_pylist(rows, schema=table.schema))


def test_flow_refuses_mixed_partition_within_a_site(tmp_path: Path) -> None:
    source = register_file(tmp_path)
    table = pq.read_table(source)
    rows = table.to_pylist()
    unit = next(row for row in rows if row["entity_kind"] == "collection_unit")
    unit["source_partition"] = "another-source"
    with pytest.raises(ValueError, match="source partition"):
        coverage(pa.Table.from_pylist(rows, schema=table.schema))


def test_empty_neotoma_source_frame_is_an_explicit_zero(tmp_path: Path) -> None:
    (tmp_path / "artifacts").mkdir()
    register = reconcile_register([], [], [], [], [], set())
    path = tmp_path / "artifacts/empty.parquet"
    write_register(
        register,
        repository=tmp_path,
        output=path,
        source_snapshot="snapshot",
        relational_manifest_sha256="a" * 64,
        screen_sha256="c" * 64,
        query_sha256="b" * 64,
        query_captured_at="2026-10-01T00:00:00Z",
    )
    summary = coverage(pq.read_table(path))
    assert summary["query_sites"] == 0 and summary["totals"]["site"] == 0


def test_flow_does_not_overwrite_or_follow_escape(tmp_path: Path) -> None:
    source = register_file(tmp_path)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    output = tmp_path / "artifacts/coverage-flow.svg"
    write_flow(tmp_path, source, digest, output)
    expected = output.read_bytes()
    with pytest.raises(FileExistsError):
        write_flow(tmp_path, source, digest, output)
    assert output.read_bytes() == expected
    (tmp_path / "artifacts/escape").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="inside repository artifacts"):
        write_flow(tmp_path, source, digest, tmp_path / "artifacts/escape/out.svg")
    assert not (tmp_path / "out.svg").exists()


def test_source_label_query_and_assignment_all_appear_in_union(tmp_path: Path) -> None:
    (tmp_path / "artifacts").mkdir()
    sites: list[dict[str, Any]] = [
        {
            "site_id": "label",
            "source_site_id": 1,
            "country_code": "NO",
            "source_geopolitical": ["Sweden"],
        },
        {"site_id": "assigned", "source_site_id": 2, "country_code": "SE"},
        {"site_id": "query", "source_site_id": 3, "country_code": "UNASSIGNED"},
    ]
    register = reconcile_register(sites, [], [], [], [], {3})
    path = tmp_path / "artifacts/all-three.parquet"
    write_register(
        register,
        repository=tmp_path,
        output=path,
        source_snapshot="snapshot",
        relational_manifest_sha256="a" * 64,
        screen_sha256="b" * 64,
        query_sha256="c" * 64,
        query_captured_at="capture",
    )
    summary = coverage(pq.read_table(path))
    assert summary["source_label_sweden_sites"] == 1
    assert summary["query_sites"] == summary["assigned_sweden_sites"] == 1
    assert summary["totals"]["site"] == 3
    image = tmp_path / "artifacts/flow.svg"
    write_flow(tmp_path, path, hashlib.sha256(path.read_bytes()).hexdigest(), image)
    content = image.read_text()
    assert "Source-labelled: 1 sites" in content
    assert "Union: 3 sites" in content


def test_distinct_local_sites_cannot_share_a_native_identity(tmp_path: Path) -> None:
    source = register_file(tmp_path)
    table = pq.read_table(source)
    rows = table.to_pylist()
    duplicate = dict(next(row for row in rows if row["entity_kind"] == "site"))
    duplicate["site_id"] = "different-local-site"
    rows.append(duplicate)
    with pytest.raises(ValueError, match="duplicate native site"):
        coverage(pa.Table.from_pylist(rows, schema=table.schema))
