"""Round-trip and confinement controls for the Swedish register artifact."""

import json
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    reconcile_register,
)
from bijux_pollenomics_dev.source_completion.swedish_register.parquet import (
    SCHEMA,
    write_register,
)


def arguments(tmp_path: Path) -> Any:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    register = reconcile_register(
        [{"site_id": "s", "source_site_id": 1, "country_code": "UNASSIGNED"}],
        [{"site_id": "s", "collection_unit_id": "u", "country_code": "UNASSIGNED"}],
        [],
        [],
        [],
        {1},
    )
    return {
        "register": register,
        "repository": tmp_path,
        "output": artifacts / "register.parquet",
        "source_snapshot": "retained-source",
        "relational_manifest_sha256": "a" * 64,
        "screen_sha256": "c" * 64,
        "query_sha256": "b" * 64,
        "query_captured_at": "2026-10-01T09:04:25Z",
    }


def test_real_parquet_roundtrip_preserves_empty_owner_and_metadata(
    tmp_path: Path,
) -> None:
    args = arguments(tmp_path)
    write_register(**args)
    table = pq.read_table(args["output"])
    assert table.schema.remove_metadata() == SCHEMA
    assert [row["entity_kind"] for row in table.to_pylist()] == [
        "site",
        "collection_unit",
    ]
    assert all(row["country_code"] == "UNASSIGNED" for row in table.to_pylist())
    assert table.to_pylist()[1]["sample_id"] is None
    metadata = json.loads(table.schema.metadata[b"bijux.source_register"])
    assert metadata["query_sha256"] == "b" * 64
    assert metadata["screen_sha256"] == "c" * 64
    assert metadata["source_snapshot"] == "retained-source"


def test_existing_output_and_outside_artifact_path_are_refused(tmp_path: Path) -> None:
    args = arguments(tmp_path)
    write_register(**args)
    first = args["output"].read_bytes()
    with pytest.raises(FileExistsError):
        write_register(**args)
    assert args["output"].read_bytes() == first
    args["output"] = tmp_path / "outside.parquet"
    with pytest.raises(ValueError, match="inside repository artifacts"):
        write_register(**args)
    assert not args["output"].exists()


def test_escape_symlink_and_failed_writer_leave_no_artifact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    args = arguments(tmp_path)
    link = tmp_path / "artifacts" / "escape"
    link.symlink_to(tmp_path, target_is_directory=True)
    args["output"] = link / "escaped.parquet"
    with pytest.raises(ValueError, match="inside repository artifacts"):
        write_register(**args)
    args["output"] = tmp_path / "artifacts" / "failed.parquet"

    def fail(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("write refused")

    monkeypatch.setattr(pq, "write_table", fail)
    with pytest.raises(RuntimeError, match="write refused"):
        write_register(**args)
    assert not args["output"].exists()
    assert list((tmp_path / "artifacts").glob("*.parquet")) == []


def test_legacy_v1_artifact_remains_readable_without_new_claims(tmp_path: Path) -> None:
    import pyarrow as pa

    from bijux_pollenomics_dev.source_completion.swedish_register.coverage import (
        coverage,
    )
    from bijux_pollenomics_dev.source_completion.swedish_register.model import (
        register_records,
    )
    from bijux_pollenomics_dev.source_completion.swedish_register.parquet import (
        LEGACY_SCHEMA,
    )

    args = arguments(tmp_path)
    metadata = {
        "schema_version": "swedish-source-register.v1",
        "source_partition": "neotoma",
    }
    table = pa.Table.from_pylist(
        register_records(args["register"]),
        schema=LEGACY_SCHEMA.with_metadata(
            {b"bijux.source_register": json.dumps(metadata).encode()}
        ),
    )
    result = coverage(table)
    assert result["provenance"]["schema_version"] == "swedish-source-register.v1"
    assert result["totals"]["site"] == 1


def test_mapping_country_label_is_refused_before_parquet_publication(
    tmp_path: Path,
) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    with pytest.raises(ValueError, match="Unsupported source geopolitical"):
        reconcile_register(
            [
                {
                    "site_id": "s",
                    "source_site_id": 1,
                    "country_code": "UNASSIGNED",
                    "source_geopolitical": [{"country": "Sweden"}],
                }
            ],
            [],
            [],
            [],
            [],
            set(),
        )
    assert not list(artifacts.iterdir())
