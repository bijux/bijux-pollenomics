"""The producer routes refused sources before numeric readers or aggregation."""

from __future__ import annotations

from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.materialization.counts import assess_count
from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import digest
from bijux_pollenomics.collection.sources.neotoma.relational.variables import (
    unit_family,
    variable_id,
)
from bijux_pollenomics_dev.source_completion.pollen_count_balance import source
from bijux_pollenomics_dev.source_completion.swedish_register import coverage


def test_complete_roster_keeps_denied_numeric_fields_null_before_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    owners = [
        {
            "sample_id": f"neotoma:sample:{i}",
            "dataset_id": f"neotoma:dataset:{i}",
            "collection_unit_id": f"neotoma:collection-unit:{i}",
            "site_id": f"neotoma:site:{i}",
            "country_code": "SE",
            "screen_status": "refused",
        }
        for i in (1, 2)
    ]
    rows = [{**owner, "entity_kind": "sample"} for owner in owners] + [
        {**owner, "entity_kind": "dataset"} for owner in owners
    ]
    register = tmp_path / "register.parquet"
    pq.write_table(pa.Table.from_pylist(rows), register)
    manifest = {
        "source_snapshot_id": "snapshot",
        "build_id": "build",
        "surfaces": {"samples": {"row_count": 2}, "observations": {"row_count": 2}},
    }
    manifest_bytes = json.dumps(manifest).encode()
    screen = {
        "source_snapshot_id": "snapshot",
        "normalized_build_id": "build",
        "normalized_manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "sample_decisions": owners,
    }
    screen_bytes = json.dumps(screen).encode()
    screen_path = tmp_path / "screen.json"
    screen_path.write_bytes(screen_bytes)
    provenance = {
        "source_snapshot": "snapshot",
        "relational_manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "screen_sha256": sha256(screen_bytes).hexdigest(),
    }
    monkeypatch.setattr(coverage, "coverage", lambda _table: {"provenance": provenance})
    observation_rows = []
    native = {}
    for owner in owners:
        payload = {
            "value": 2,
            "units": "NISP",
            "element": "pollen",
            "elementtype": "pollen",
            "taxonid": 1,
        }
        identity = f"neotoma:observation:{owner['sample_id'].rsplit(':', 1)[1]}:{digest(payload)[:20]}:1"
        observation_rows.append(
            {
                **owner,
                "observation_id": identity,
                "variable_id": variable_id(payload),
                "source_payload": payload,
                "source_value": 2,
                "source_unit": "NISP",
                "source_taxon_id": 1,
                "source_reported_name": None,
                "source_element": "pollen",
                "source_element_type": "pollen",
                "source_ecological_group": None,
                "source_taxon_group": None,
                "source_context": None,
                "source_denominator": None,
                "denominator_status": "not_provided_by_source",
                "unit_family": unit_family("NISP"),
                "detection_status": "reported_value",
            }
        )
        if owner["dataset_id"] == "neotoma:dataset:1":
            from bijux_pollenomics_dev.source_completion.pollen_count_balance.measurements import (
                NumberToken,
            )

            native[identity] = {
                **owner,
                "payload_digest": digest(payload),
                "numeric_token": NumberToken("2"),
                "value_present": True,
                "locator": {"part": "part-001.json"},
            }

    class Row:
        def __init__(self, payload: dict[str, Any]):
            self.data = payload

        def payload(self) -> dict[str, Any]:
            return self.data

        def locator(self) -> dict[str, Any]:
            return {"source": "synthetic", "row": self.data["sample_id"]}

    class Evidence:
        def __init__(self) -> None:
            self.manifest_bytes = manifest_bytes

        def manifest(self) -> dict[str, Any]:
            return manifest

        def rows(self, surface: str) -> list[Row]:
            assert surface in {"samples", "observations"}
            return [
                Row(row)
                for row in (owners if surface == "samples" else observation_rows)
            ]

        def assert_unchanged(self) -> None:
            pass

        def input_records(self) -> list[Any]:
            return []

    evidence = Evidence()
    monkeypatch.setattr(source, "read_neotoma_evidence", lambda *_args: evidence)
    access = SimpleNamespace(
        permitted={1: SimpleNamespace(value={1: [{"value": 2}]})},
        refusals={2: "current_public_download_unavailable"},
        assert_unchanged=lambda: None,
        receipt=lambda: {"synthetic": True},
        metadata={},
    )
    purposes: list[str] = []

    def capture(*_args: Any, **kwargs: Any) -> Any:
        purposes.append(kwargs["purpose"])
        return access

    monkeypatch.setattr(source, "capture_access", capture)
    monkeypatch.setattr(
        source,
        "materialize_count_details",
        lambda _evidence, permitted, **_kwargs: permitted,
    )

    def tokens(_evidence: Any, selected: dict[str, Any]) -> dict[str, Any]:
        assert set(selected) == {"neotoma:sample:1"}
        return native

    monkeypatch.setattr(source, "native_tokens", tokens)
    read_ids = []

    def reader(row: dict[str, Any]) -> Any:
        assert row["dataset_id"] == "neotoma:dataset:1"
        read_ids.append(row["observation_id"])
        return assess_count(row)

    monkeypatch.setattr(source, "assess_count", reader)
    result = source.collect(
        tmp_path,
        tmp_path,
        register,
        sha256(register.read_bytes()).hexdigest(),
        screen_path,
        policy=tmp_path,
        capture_receipt=tmp_path,
        trusted_capture_sha256="a" * 64,
        public_responses=tmp_path,
    )
    assert purposes == ["swedish-count-balance"]
    assert len(read_ids) == 1
    assert result["counts"]["samples"] == 2
    assert result["counts"]["permitted_samples"] == 1
    blocked = next(
        row for row in result["observations"] if row["source_use_status"] == "blocked"
    )
    assert blocked["numeric_token"] is None
    assert blocked["source_payload_json"] is None
    assert blocked["source_unit"] is None
    assert blocked["source_reported_name"] is None
    assert result["samples"][1]["reader_count_candidate_rows"] is None
    assert result["samples"][1]["pollen_candidate_sums_by_exact_unit"] is None
    assert result["samples"][0]["native_pollen_integer_rows"] == 1
    assert result["samples"][0]["retained_screen_status"] == "refused"
    assert (
        result["samples"][0]["current_screen_status"]
        == "not_reassessed_for_observed_counts"
    )

    class DetachedMetadata:
        def __init__(self) -> None:
            self.reads = 0

        @property
        def value(self) -> dict[str, Any]:
            self.reads += 1
            return {
                "dataset": {
                    "datasetnotes": {"value": None},
                    "doi": {"value": []},
                    "datasetpi": {"present": True, "value": []},
                },
                "samples": {
                    "1": {
                        "depth": {
                            "present": True,
                            "value": Decimal("0.100000000000000000001"),
                        }
                    }
                },
            }

    detached = DetachedMetadata()
    access.metadata = {1: detached}
    metadata_result = source.collect(
        tmp_path,
        tmp_path,
        register,
        sha256(register.read_bytes()).hexdigest(),
        screen_path,
        policy=tmp_path,
        capture_receipt=tmp_path,
        trusted_capture_sha256="a" * 64,
        public_responses=tmp_path,
        purpose="swedish-counting-protocol-review",
    )
    assert purposes[-1] == "swedish-counting-protocol-review"
    assert detached.reads == 1
    support = json.loads(
        metadata_result["samples"][0]["source_sample_support"], parse_float=Decimal
    )
    assert support["depth"]["value"] == Decimal("0.100000000000000000001")
    assert (
        '"value": 0.100000000000000000001'
        in metadata_result["samples"][0]["source_sample_support"]
    )
