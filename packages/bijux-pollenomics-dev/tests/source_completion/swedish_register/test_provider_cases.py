"""Provider case captures preserve vintage and reconcile native ownership."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    reconcile_register,
)
from bijux_pollenomics_dev.source_completion.swedish_register.parquet import (
    write_register,
)
from bijux_pollenomics_dev.source_completion.swedish_register.provider_cases import (
    assess,
    write_review,
)


def prepared(root: Path) -> tuple[Path, Path, dict[str, Any]]:
    (root / "artifacts").mkdir()
    sources = root / "artifacts/sources"
    sources.mkdir()
    sites: list[dict[str, Any]] = [
        {
            "site_id": "neotoma:site:1",
            "source_site_id": 1,
            "country_code": "SE",
            "source_payload": {"sitename": "Assigned"},
        },
        {
            "site_id": "neotoma:site:2",
            "source_site_id": 2,
            "country_code": "UNASSIGNED",
            "source_payload": {"sitename": "Query"},
        },
    ]
    unit: dict[str, Any] = {
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:3",
        "country_code": "SE",
    }
    dataset = dict(unit, dataset_id="neotoma:dataset:4")
    samples = [dict(dataset, sample_id=f"neotoma:sample:{i}") for i in (5, 6)]
    screen = [
        dict(
            row,
            screen_status="refused",
            lra_admission_status="refused",
            reason_codes=["age_missing"],
            owned_comparable_age_claim_ids=[],
        )
        for row in samples
    ]
    register = reconcile_register(sites, [unit], [dataset], samples, screen, {2})
    parquet = root / "artifacts/register.parquet"
    write_register(
        register,
        repository=root,
        output=parquet,
        source_snapshot="snapshot",
        relational_manifest_sha256="a" * 64,
        screen_sha256="c" * 64,
        query_sha256="b" * 64,
        query_captured_at="2026-10-01T00:00:00Z",
    )
    frozen = {
        "status": "success",
        "data": [
            {
                "download": {
                    "data": {
                        "site": {
                            "siteid": 1,
                            "sitename": "Assigned",
                            "geopolitical": ["Sweden"],
                            "dataset": {"datasetid": 4},
                            "collectionunit": {"collectionunitid": 3},
                        },
                        "samples": [{"sampleid": 5}, {"sampleid": 6}],
                    }
                }
            }
        ],
    }
    bodies: list[tuple[str, int, dict[str, Any]]] = [
        ("site", 1, {"status": "success", "data": []}),
        (
            "site",
            2,
            {"status": "success", "data": [{"siteid": 2, "sitename": "Query"}]},
        ),
        ("datasets", 4, {"status": "success", "data": []}),
        ("frozen", 4, frozen),
    ]
    entries: list[dict[str, Any]] = []
    for kind, native_id, body in bodies:
        relative = f"{kind}-{native_id}.json"
        raw = json.dumps(body, sort_keys=True).encode()
        (sources / relative).write_bytes(raw)
        entries.append(
            {
                "kind": kind,
                "native_id": native_id,
                "path": relative,
                "url": f"https://api.neotomadb.org/v2.0/data/{'sites' if kind == 'site' else kind}/{native_id}",
                "sha256": hashlib.sha256(raw).hexdigest(),
                "captured_utc": "2026-12-24T00:00:00Z",
                "http_status": 200,
            }
        )
    manifest = {
        "schema_version": "neotoma-provider-case-capture.v1",
        "sources": entries,
    }
    return parquet, sources, manifest


def test_separately_dated_endpoint_observations_preserve_frozen_owners(
    tmp_path: Path,
) -> None:
    parquet, sources, manifest = prepared(tmp_path)
    result = assess(pq.read_table(parquet), manifest, sources)
    assert result["query_captured_at"] == "2026-10-01T00:00:00Z"
    first, second = result["cases"]
    assert (
        first["query_relation"] == "assigned_only"
        and first["current_site_response"] == "empty_data_array"
    )
    assert (
        first["retained_collection_units"],
        first["retained_datasets"],
        first["retained_samples"],
    ) == (1, 1, 2)
    assert (
        second["query_relation"] == "query_only"
        and second["current_site_response"] == "one_matching_site"
    )
    assert second["country_code"] == "UNASSIGNED" and second["retained_samples"] == 0
    frozen = first["frozen_datasets"][0]
    assert (
        frozen["frozen_sample_count"],
        frozen["retained_sample_count"],
        frozen["shared_sample_count"],
    ) == (2, 2, 2)
    assert frozen["current_dataset_response"] == "empty_data_array"
    assert "do not establish deletion" in result["scope"]


def test_tampered_source_or_duplicate_sample_is_refused(tmp_path: Path) -> None:
    parquet, sources, manifest = prepared(tmp_path)
    path = sources / "frozen-4.json"
    raw = path.read_bytes()
    path.write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="captured identity"):
        assess(pq.read_table(parquet), manifest, sources)
    body = json.loads(raw)
    body["data"][0]["download"]["data"]["samples"][1]["sampleid"] = 5
    changed = json.dumps(body).encode()
    path.write_bytes(changed)
    next(row for row in manifest["sources"] if row["kind"] == "frozen")["sha256"] = (
        hashlib.sha256(changed).hexdigest()
    )
    with pytest.raises(ValueError, match="duplicated"):
        assess(pq.read_table(parquet), manifest, sources)


def test_review_requires_exact_manifest_and_register_bytes(tmp_path: Path) -> None:
    parquet, sources, manifest = prepared(tmp_path)
    manifest_path = sources / "manifest.json"
    manifest_path.write_text(json.dumps(manifest))
    out = tmp_path / "artifacts/review.json"
    with pytest.raises(ValueError, match="expected identities"):
        write_review(
            tmp_path,
            parquet,
            "0" * 64,
            manifest_path,
            hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            out,
        )
    assert not out.exists()


@pytest.mark.parametrize("field", ["site", "dataset", "unit"])
def test_frozen_native_owner_ids_reject_float_equivalents(
    tmp_path: Path, field: str
) -> None:
    parquet, sources, manifest = prepared(tmp_path)
    entry = next(row for row in manifest["sources"] if row["kind"] == "frozen")
    path = sources / entry["path"]
    document = json.loads(path.read_bytes())
    site = document["data"][0]["download"]["data"]["site"]
    if field == "site":
        site["siteid"] = float(site["siteid"])
    elif field == "dataset":
        site["dataset"]["datasetid"] = float(site["dataset"]["datasetid"])
    else:
        site["collectionunit"]["collectionunitid"] = float(
            site["collectionunit"]["collectionunitid"]
        )
    content = json.dumps(document, sort_keys=True).encode()
    path.write_bytes(content)
    entry["sha256"] = hashlib.sha256(content).hexdigest()
    with pytest.raises(ValueError):
        assess(pq.read_table(parquet), manifest, sources)
