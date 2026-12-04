"""Validate collection counts before writing the summary."""

from __future__ import annotations

from dataclasses import asdict, replace
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.contracts.models import DataCollectionSummary
from bijux_pollenomics.collection.contracts.summary import (
    validate_collection_summary_file,
)
from bijux_pollenomics.collection.workflow.materialization.reports import (
    initialize_source_counts,
)
from bijux_pollenomics.collection.workflow.materialization.summary import (
    write_collection_summary,
)


def _summary(path: Path) -> DataCollectionSummary:
    return DataCollectionSummary(
        generated_on="2026-12-04",
        output_root=path.parent,
        version="fixture",
        collected_sources=(),
        source_output_roots={},
        source_metadata={},
        source_hashes={},
        source_provenance={},
        source_replacement_rules={},
        source_traceability={},
        contract_artifacts=dict.fromkeys(
            (
                "source_family_contracts",
                "source_family_evidence_stage_matrix",
                "source_spatiotemporal_posture_registry",
                "source_fact_ownership_registry",
                "evidence_artifact_contracts",
            ),
            "fixture",
        ),
        source_family_state_rows=(),
        boundary_source=None,
        **initialize_source_counts(),
        summary_path=path,
    )


@pytest.mark.parametrize("field", sorted(initialize_source_counts()))
@pytest.mark.parametrize("value", [None, False, "0", -1])
def test_invalid_counts_leave_existing_summary_untouched(
    tmp_path: Path, field: str, value: object
) -> None:
    path = tmp_path / "collection_summary.json"
    path.write_bytes(b"previous summary bytes")
    summary = replace(_summary(path), **{field: cast(Any, value)})
    with pytest.raises(ValueError, match=field):
        write_collection_summary(summary)
    assert path.read_bytes() == b"previous summary bytes"


def test_valid_summary_preserves_existing_json_bytes(tmp_path: Path) -> None:
    path = tmp_path / "collection_summary.json"
    summary = _summary(path)
    payload = asdict(summary)
    payload["output_root"] = str(summary.output_root)
    payload["summary_path"] = str(summary.summary_path)
    expected = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
    write_collection_summary(summary)
    assert path.read_bytes() == expected
    assert validate_collection_summary_file(path)["landclim_site_count"] == 0


def test_invalid_count_does_not_create_summary(tmp_path: Path) -> None:
    path = tmp_path / "collection_summary.json"
    summary = replace(_summary(path), landclim_site_count=-1)
    with pytest.raises(ValueError, match="landclim_site_count"):
        write_collection_summary(summary)
    assert not path.exists()
