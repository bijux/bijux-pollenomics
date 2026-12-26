"""Native occurrence identities survive repetition and expose equal-total swaps."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import digest
from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics_dev.source_completion.pollen_count_balance.native import (
    native_tokens,
    observation_token,
)
from bijux_pollenomics_dev.source_completion.pollen_count_balance.source import (
    require_register_sources,
)


def authority(tmp_path: Path) -> tuple[NeotomaEvidence, dict[str, dict[str, Any]]]:
    payload = {
        "rows": [
            {
                "site": {
                    "siteid": 1,
                    "collectionunit": {
                        "collectionunitid": 2,
                        "dataset": {
                            "datasetid": 3,
                            "samples": [
                                {
                                    "sampleid": 4,
                                    "datum": [{"value": 2.125}, {"value": 2.125}],
                                }
                            ],
                        },
                    },
                }
            }
        ]
    }
    raw = json.dumps(payload).encode()
    (tmp_path / "part-001.json").write_bytes(raw)
    evidence = NeotomaEvidence(
        tmp_path, tmp_path, b"{}", (("part-001.json", sha256(raw).hexdigest()),), ()
    )
    owner = {
        "sample_id": "neotoma:sample:4",
        "dataset_id": "neotoma:dataset:3",
        "collection_unit_id": "neotoma:collection-unit:2",
        "site_id": "neotoma:site:1",
    }
    return evidence, {"neotoma:sample:4": owner}


def test_repeated_native_occurrences_retain_ordinals_and_tokens(tmp_path: Path) -> None:
    evidence, selected = authority(tmp_path)
    output = native_tokens(evidence, selected)
    assert len(output) == 2
    assert {key.rsplit(":", 1)[1] for key in output} == {"1", "2"}
    assert {row["numeric_token"] for row in output.values()} == {"2.125"}
    assert {row["locator"]["datum"] for row in output.values()} == {0, 1}


def test_cross_unit_equal_size_swap_refused(tmp_path: Path) -> None:
    evidence, selected = authority(tmp_path)
    selected["neotoma:sample:4"]["collection_unit_id"] = "neotoma:collection-unit:99"
    with pytest.raises(ValueError, match="registered owner"):
        native_tokens(evidence, selected)


def test_missing_sample_and_replaced_raw_source_refused(tmp_path: Path) -> None:
    evidence, selected = authority(tmp_path)
    selected["neotoma:sample:5"] = {
        **selected["neotoma:sample:4"],
        "sample_id": "neotoma:sample:5",
    }
    with pytest.raises(ValueError, match="every registered sample"):
        native_tokens(evidence, selected)
    (tmp_path / "part-001.json").write_text("{}")
    with pytest.raises(ValueError, match="Raw part changed"):
        native_tokens(evidence, selected)


def test_input_receipts_do_not_mix_source_or_screen_revisions() -> None:
    manifest = {"source_snapshot_id": "source", "build_id": "build"}
    manifest_bytes = b"manifest"
    screen = {
        "source_snapshot_id": "source",
        "normalized_build_id": "build",
        "normalized_manifest_sha256": sha256(manifest_bytes).hexdigest(),
    }
    screen_bytes = b"screen"
    provenance = {
        "source_snapshot": "source",
        "relational_manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "screen_sha256": sha256(screen_bytes).hexdigest(),
    }
    require_register_sources(provenance, manifest, manifest_bytes, screen, screen_bytes)
    with pytest.raises(ValueError, match="identities differ"):
        require_register_sources(
            provenance, manifest, manifest_bytes, screen, b"another-screen"
        )


def test_equal_total_measurements_cannot_move_between_owned_samples() -> None:
    native: dict[str, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []
    for identifier, value in [("first", 2), ("second", 3)]:
        row = {
            "observation_id": identifier,
            "sample_id": identifier,
            "dataset_id": identifier,
            "collection_unit_id": identifier,
            "site_id": identifier,
            "source_payload": {"value": value},
        }
        rows.append(row)
        native[identifier] = {**row, "payload_digest": digest(row["source_payload"])}
    for row in rows:
        observation_token(row, native, set())
    first, second = rows
    first["source_payload"], second["source_payload"] = (
        second["source_payload"],
        first["source_payload"],
    )
    assert sum(row["source_payload"]["value"] for row in rows) == 5
    for row in rows:
        with pytest.raises(ValueError, match="native occurrence ledger"):
            observation_token(row, native, set())
