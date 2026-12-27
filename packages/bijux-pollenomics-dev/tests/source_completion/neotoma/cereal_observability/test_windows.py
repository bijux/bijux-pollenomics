"""The source-window adapter refuses unbound scopes before reading age values."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability import windows
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    CEREAL_OBSERVABILITY,
)


def fixture() -> dict[str, Any]:
    return {
        "samples": [
            {
                "sample_id": f"neotoma:sample:{i}",
                "dataset_id": "neotoma:dataset:19913",
                "site_id": "neotoma:site:13338",
                "collection_unit_id": "neotoma:collection-unit:14910",
                "country_code": "SE",
            }
            for i in range(1, 108)
        ],
        "source_use": {"purpose": CEREAL_OBSERVABILITY},
        "source_inputs": [],
        "source_snapshot_id": "snapshot",
    }


@pytest.mark.parametrize(
    "change", ["purpose", "missing", "duplicate", "site", "unit", "source"]
)
def test_unbound_count_scope_refuses_before_age_decode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    counts = fixture()
    if change == "purpose":
        counts["source_use"]["purpose"] = "swedish-observed-site-profiles"
    elif change == "missing":
        counts["samples"].pop()
    elif change == "duplicate":
        counts["samples"][-1] = counts["samples"][0]
    elif change == "site":
        counts["samples"][0]["site_id"] = "neotoma:site:1"
    elif change == "unit":
        counts["samples"][0]["collection_unit_id"] = "neotoma:collection-unit:1"
    else:
        monkeypatch.setattr(
            windows,
            "read_neotoma_evidence",
            lambda *_args: SimpleNamespace(
                input_records=lambda: [{"changed": True}],
                manifest=lambda: {"source_snapshot_id": "snapshot"},
            ),
        )
    with pytest.raises(ValueError):
        windows.capture_reporting_windows(
            counts,
            tmp_path,
            tmp_path,
            policy=tmp_path / "unread-policy",
            capture_receipt=tmp_path / "unread-receipt",
            trusted_capture_sha256="a" * 64,
            public_responses=tmp_path,
        )


@pytest.mark.parametrize("serialized", [False, True])
@pytest.mark.parametrize("missing_projection", [False, True])
def test_real_materializer_accepts_native_or_json_plan_sources(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    serialized: bool,
    missing_projection: bool,
) -> None:
    from dataclasses import asdict
    from hashlib import sha256
    import json
    from typing import cast

    from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
        NeotomaEvidence,
    )
    from bijux_pollenomics.evidence.source_use.decisions import SourceIdentity
    from bijux_pollenomics.evidence.source_use.materialization import (
        MaterializationPlan,
    )
    from bijux_pollenomics_dev.source_completion.swedish_source_use import (
        neotoma_chronology,
    )
    from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
        CEREAL_REPORTING_WINDOWS,
    )

    counts = fixture()
    counts["source_snapshot_id"] = "sha256:" + "a" * 64
    native = {
        "siteid": 13338,
        "collectionunit": {
            "collectionunitid": 14910,
            "chronologies": [],
            "dataset": {
                "datasetid": 19913,
                "database": "European Pollen Database",
                "doi": ["10.21233/synthetic"],
                "samples": [{"sampleid": i, "ages": []} for i in range(1, 108)],
            },
        },
    }
    part = json.dumps({"rows": [{"site": native}]}).encode()
    (tmp_path / "part-001.json").write_bytes(part)
    public = json.dumps({"status": "success", "data": [{"site": native}]}).encode()
    policy = b"synthetic licence evidence"
    monkeypatch.setattr(
        neotoma_chronology, "_POLICY_SHA256", sha256(policy).hexdigest()
    )
    receipt = json.dumps(
        {
            "policy_sha256": sha256(policy).hexdigest(),
            "results": [
                {
                    "dataset_id": 19913,
                    "url": "https://api.neotomadb.org/v2.0/data/downloads/19913",
                    "http_status": 200,
                    "response_sha256": sha256(public).hexdigest(),
                }
            ],
        }
    ).encode()
    paths = (tmp_path / "policy", tmp_path / "receipt", tmp_path / "19913.json")
    for path, raw in zip(paths, (policy, receipt, public), strict=True):
        path.write_bytes(raw)
    counts["source_use"]["authority_input_sha256"] = {
        str(path): sha256(path.read_bytes()).hexdigest() for path in paths
    }
    source = SourceIdentity(
        "neotoma:dataset:19913", "a" * 64, sha256(public).hexdigest()
    )
    plan = asdict(MaterializationPlan((source,), ("counts",), CEREAL_OBSERVABILITY))
    counts["source_use"]["permitted"] = {
        "neotoma:dataset:19913": {
            "plan": json.loads(json.dumps(plan)) if serialized else plan
        }
    }

    class Evidence:
        raw_root = tmp_path
        raw_files = (("part-001.json", sha256(part).hexdigest()),)

        def assert_unchanged(self) -> None:
            assert (tmp_path / "part-001.json").read_bytes() == part

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "sha256:" + "a" * 64}

        def input_records(self) -> list[Any]:
            return []

        def rows(self, name: str) -> list[Any]:
            if name != "samples":
                return []
            return [
                SimpleNamespace(
                    payload=lambda i=i: {
                        "sample_id": f"neotoma:sample:{i}",
                        "dataset_id": "neotoma:dataset:19913",
                        "site_id": "neotoma:site:13338",
                        "collection_unit_id": "neotoma:collection-unit:14910",
                        "source_payload": {"sampleid": i, "ages": []},
                        "source_depth": None,
                        "source_thickness": None,
                        "source_analysis_unit_id": None,
                    }
                )
                for i in range(1, 107 if missing_projection else 108)
            ]

    monkeypatch.setattr(
        windows,
        "read_neotoma_evidence",
        lambda *_args: cast(NeotomaEvidence, Evidence()),
    )
    if missing_projection:
        with pytest.raises(ValueError, match="roster differs"):
            windows.capture_reporting_windows(
                counts,
                tmp_path,
                tmp_path,
                policy=paths[0],
                capture_receipt=paths[1],
                trusted_capture_sha256=sha256(receipt).hexdigest(),
                public_responses=tmp_path,
            )
        return
    access = windows.capture_reporting_windows(
        counts,
        tmp_path,
        tmp_path,
        policy=paths[0],
        capture_receipt=paths[1],
        trusted_capture_sha256=sha256(receipt).hexdigest(),
        public_responses=tmp_path,
    )
    assert access.review["purpose"] == CEREAL_REPORTING_WINDOWS
    assert len(access.review["source_age_rows"]) == 107
    assert {row["status"] for row in access.review["source_age_rows"]} == {
        "source_age_unreported"
    }
    assert access.review["profile_windows"] == []
    assert {
        record["request"]["data_class"]
        for record in access.review["authorities"]["neotoma:dataset:19913"]["records"]
    } == {"chronology", "metadata", "exports"}
