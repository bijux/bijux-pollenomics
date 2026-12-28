"""Reconcile declared source identities before writing a private register."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.capture import (
    AVAILABILITY,
    QUERY_DECLARATION,
    RELATIONAL,
    SCREEN,
    capture,
)


@pytest.fixture(autouse=True)
def source_evidence_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_register import (
        capture as module,
    )

    evidence = SimpleNamespace(
        manifest=lambda: {"source_snapshot_id": "snapshot"},
        selected_owner_statuses=(("d", "accepted"),),
        owner_evidence_status="synthetic_fixture",
        unresolved_inventory_occurrences=0,
        assert_unchanged=lambda: None,
    )
    monkeypatch.setattr(module, "read_neotoma_evidence", lambda *_: evidence)


def put(path: Path, obj: object) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(obj, sort_keys=True).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def prepared(root: Path) -> Path:
    (root / "artifacts").mkdir()
    query = root / "query.json"
    query_sha = put(query, {"status": "success", "data": [{"site": {"siteid": 2}}]})
    sites: list[dict[str, Any]] = [
        {"site_id": "s1", "source_site_id": 1, "country_code": "SE"},
        {"site_id": "s2", "source_site_id": 2, "country_code": "UNASSIGNED"},
    ]
    unit: dict[str, Any] = {
        "site_id": "s2",
        "collection_unit_id": "u",
        "country_code": "UNASSIGNED",
    }
    dataset = dict(unit, dataset_id="d")
    sample = dict(dataset, sample_id="p")
    decisions = [
        dict(
            sample,
            screen_status="refused",
            lra_admission_status="refused",
            reason_codes=["age_missing"],
            owned_comparable_age_claim_ids=[],
        )
    ]
    manifest: dict[str, Any] = {
        "schema_version": "neotoma-relational-materialization-manifest.v1",
        "source_family": "neotoma",
        "relational_snapshot_schema_version": "snapshot.v1",
        "build_id": "build",
        "source_snapshot_id": "snapshot",
        "surfaces": {},
    }
    for name, rows in (
        ("sites", sites),
        ("collection_units", [unit]),
        ("datasets", [dataset]),
        ("samples", [sample]),
        ("age_claims", []),
    ):
        relative = f"surfaces/{name}/part-00001.json"
        obj = {
            "schema_version": "neotoma-relational-part.v1",
            "relational_snapshot_schema_version": "snapshot.v1",
            "surface_schema_version": f"{name}.v1",
            "source_family": "neotoma",
            "part_number": 1,
            "part_count": 1,
            "surface": name,
            "build_id": "build",
            "source_snapshot_id": "snapshot",
            "row_count": len(rows),
            "rows": rows,
        }
        sha = put(root / RELATIONAL / relative, obj)
        manifest["surfaces"][name] = {
            "parts": [
                {
                    "path": relative,
                    "sha256": sha,
                    "part_number": 1,
                    "row_count": len(rows),
                    "schema_version": "neotoma-relational-part.v1",
                }
            ],
            "part_count": 1,
            "row_count": len(rows),
            "schema_version": f"{name}.v1",
        }
    manifest_sha = put(root / RELATIONAL / "manifest.json", manifest)
    put(
        root / SCREEN,
        {
            "normalized_manifest_sha256": manifest_sha,
            "normalized_build_id": "build",
            "sample_decisions": decisions,
        },
    )
    put(
        root / QUERY_DECLARATION,
        {
            "sources": [
                {"file": "neotoma-sweden-datasets-current.json", "sha256": query_sha}
            ],
            "relational_manifest_sha256": manifest_sha,
            "source_capture_utc": "2026-10-01T00:00:00Z",
        },
    )
    put(
        root / AVAILABILITY,
        {
            "relational_manifest_sha256": manifest_sha,
            "source_capture_utc": "2026-10-01T00:00:00Z",
            "neotoma_inventory": {
                "source_sha256": query_sha,
                "records": 1,
                "unique_site_ids": 1,
                "site_ids_sha256_newline_utf8": hashlib.sha256(b"2\n").hexdigest(),
            },
        },
    )
    return query


def test_capture_roundtrips_declared_union(tmp_path: Path) -> None:
    query = prepared(tmp_path)
    output = tmp_path / "artifacts/register.parquet"
    screen_sha = hashlib.sha256((tmp_path / SCREEN).read_bytes()).hexdigest()
    availability_sha = hashlib.sha256(
        (tmp_path / AVAILABILITY).read_bytes()
    ).hexdigest()
    assert capture(tmp_path, query, output, screen_sha, availability_sha) == {
        "sites": 2,
        "collection_units": 1,
        "datasets": 1,
        "samples": 1,
    }
    rows = pq.read_table(output).to_pylist()
    assert len(rows) == 5
    assert next(row for row in rows if row["sample_id"] == "p")["reason_codes"] == [
        "age_missing"
    ]


@pytest.mark.parametrize("changed", ["query", "part", "screen", "availability"])
def test_capture_rejects_changed_evidence_before_output(
    tmp_path: Path, changed: str
) -> None:
    query = prepared(tmp_path)
    screen_sha = hashlib.sha256((tmp_path / SCREEN).read_bytes()).hexdigest()
    availability_sha = hashlib.sha256(
        (tmp_path / AVAILABILITY).read_bytes()
    ).hexdigest()
    target = {
        "query": query,
        "part": tmp_path / RELATIONAL / "surfaces/sites/part-00001.json",
        "screen": tmp_path / SCREEN,
        "availability": tmp_path / AVAILABILITY,
    }[changed]
    if changed == "screen":
        data = json.loads(target.read_text())
        data["normalized_manifest_sha256"] = "0" * 64
        put(target, data)
    else:
        target.write_bytes(target.read_bytes() + b" ")
    output = tmp_path / "artifacts/register.parquet"
    with pytest.raises(ValueError):
        capture(tmp_path, query, output, screen_sha, availability_sha)
    assert not output.exists()


def test_equal_count_query_replacement_fails_membership_digest(tmp_path: Path) -> None:
    query = prepared(tmp_path)
    query_sha = put(query, {"status": "success", "data": [{"site": {"siteid": 1}}]})
    declaration = json.loads((tmp_path / QUERY_DECLARATION).read_text())
    declaration["sources"][0]["sha256"] = query_sha
    put(tmp_path / QUERY_DECLARATION, declaration)
    availability = json.loads((tmp_path / AVAILABILITY).read_text())
    availability["neotoma_inventory"]["source_sha256"] = query_sha
    availability_sha = put(tmp_path / AVAILABILITY, availability)
    screen_sha = hashlib.sha256((tmp_path / SCREEN).read_bytes()).hexdigest()
    output = tmp_path / "artifacts/register.parquet"
    with pytest.raises(ValueError, match="Query membership"):
        capture(tmp_path, query, output, screen_sha, availability_sha)
    assert not output.exists()


def test_capture_refuses_conflicting_query_vintage(tmp_path: Path) -> None:
    query = prepared(tmp_path)
    availability = json.loads((tmp_path / AVAILABILITY).read_text())
    availability["source_capture_utc"] = "2026-10-02T00:00:00Z"
    availability_sha = put(tmp_path / AVAILABILITY, availability)
    screen_sha = hashlib.sha256((tmp_path / SCREEN).read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="Query membership"):
        capture(
            tmp_path,
            query,
            tmp_path / "artifacts/register.parquet",
            screen_sha,
            availability_sha,
        )


def test_occurrence_audit_refuses_without_reading_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
        audit as module,
    )

    def unexpected_read(*_args: object, **_kwargs: object) -> bytes:
        raise AssertionError("refused audit opened a source")

    from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
        source_transaction,
    )

    monkeypatch.setattr(source_transaction, "read_regular_file", unexpected_read)
    with pytest.raises(ValueError, match="source pin"):
        module.audit(tmp_path, "invalid")


def test_query_rejects_boolean_site_identity_before_deduplication(
    tmp_path: Path,
) -> None:
    query = prepared(tmp_path)
    query_sha = put(
        query,
        {
            "status": "success",
            "data": [{"site": {"siteid": True}}, {"site": {"siteid": 1}}],
        },
    )
    declaration = json.loads((tmp_path / QUERY_DECLARATION).read_bytes())
    declaration["sources"][0]["sha256"] = query_sha
    put(tmp_path / QUERY_DECLARATION, declaration)
    with pytest.raises(ValueError, match="Invalid query site identifier"):
        capture(
            tmp_path,
            query,
            tmp_path / "artifacts/register.parquet",
            hashlib.sha256((tmp_path / SCREEN).read_bytes()).hexdigest(),
            hashlib.sha256((tmp_path / AVAILABILITY).read_bytes()).hexdigest(),
        )


def test_occurrence_audit_rejects_foreign_or_replaced_callable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
        audit as module,
    )

    root = Path(__file__).resolve().parents[5]
    module._runtime_sources(root)
    replacement = tmp_path / "check.py"
    replacement.write_text("# foreign owner\n")
    with monkeypatch.context() as changed:
        changed.setattr(vars(module)["check"], "__file__", str(replacement))
        with pytest.raises(ValueError, match="selected checkout"):
            module._runtime_sources(root)
    with monkeypatch.context() as changed:
        changed.setattr(vars(module)["policy_time"], "__file__", str(replacement))
        with pytest.raises(ValueError, match="selected checkout"):
            module._runtime_sources(root)
    monkeypatch.setattr(module, "expected_occurrences", lambda *_: [])
    with pytest.raises(ValueError, match="callable owner"):
        module._runtime_sources(root)


def test_occurrence_audit_refuses_replaced_published_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
        audit as module,
    )

    (tmp_path / "artifacts").mkdir()
    destination = tmp_path / "artifacts/receipt"
    monkeypatch.setattr(module, "_runtime_sources", lambda _: {"owner": b"same"})
    monkeypatch.setattr(
        module,
        "audit",
        lambda *_args, **_kwargs: (
            {"summary": {}},
            SimpleNamespace(assert_unchanged=lambda: None),
        ),
    )
    monkeypatch.setattr(
        vars(module)["subprocess"],
        "run",
        lambda *_args, **_kw: SimpleNamespace(stdout="a" * 40),
    )
    original = vars(module)["OwnedTreeWriter"].write_bytes

    def replace(writer: Any, name: str, data: bytes) -> None:
        original(writer, name, data)
        target = destination / name
        target.unlink()
        target.write_bytes(b"replacement")

    monkeypatch.setattr(vars(module)["OwnedTreeWriter"], "write_bytes", replace)
    with pytest.raises(ValueError, match="identity"):
        module.publish(tmp_path, tmp_path, "0" * 64, destination)


def test_occurrence_audit_refuses_changed_policy_owner_during_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
        audit as module,
    )

    (tmp_path / "artifacts").mkdir()
    destination = tmp_path / "artifacts/receipt"
    snapshots = iter(({"policy_time.py": b"before"}, {"policy_time.py": b"after"}))
    monkeypatch.setattr(module, "_runtime_sources", lambda _: next(snapshots))
    monkeypatch.setattr(
        module,
        "audit",
        lambda *_args, **_kwargs: (
            {"summary": {}},
            SimpleNamespace(assert_unchanged=lambda: None),
        ),
    )
    monkeypatch.setattr(
        vars(module)["subprocess"],
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(stdout="a" * 40),
    )
    with pytest.raises(ValueError, match="Runtime source owners changed"):
        module.publish(tmp_path, tmp_path, "0" * 64, destination)
