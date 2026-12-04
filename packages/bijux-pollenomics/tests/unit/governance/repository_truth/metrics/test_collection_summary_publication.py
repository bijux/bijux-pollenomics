"""Collection-summary availability in published repository truth payloads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from bijux_pollenomics.governance.repository_truth.portfolio import (
    build_repository_claim_audit,
    build_repository_truth_posture,
    render_repository_claim_audit_markdown,
    render_repository_truth_posture_markdown,
)


@pytest.mark.parametrize("available", [False, True])
def test_published_counts_expose_collection_summary_availability(
    tmp_path: Path, available: bool
) -> None:
    data = tmp_path / "data"
    docs = tmp_path / "docs"
    report = docs / "report"
    if available:
        data.mkdir()
        (data / "collection_summary.json").write_text(
            json.dumps(
                {
                    "landclim_site_count": 1,
                    "landclim_grid_cell_count": 2,
                    "neotoma_point_count": 3,
                    "sead_point_count": 4,
                    "raa_total_site_count": 5,
                    "raa_heritage_site_count": 6,
                }
            ),
            encoding="utf-8",
        )
    roots = {"data_root": data, "docs_root": docs, "report_root": report}
    for build, render in (
        (build_repository_truth_posture, render_repository_truth_posture_markdown),
        (build_repository_claim_audit, render_repository_claim_audit_markdown),
    ):
        payload = build(**roots)
        counts = cast(dict[str, object], payload["counts"])
        assert counts["collection_summary_available"] is available
        assert counts["zero_collection_summary_surfaces"] == []
        serialized = json.loads(json.dumps(payload))
        assert serialized["counts"]["collection_summary_available"] is available
        if build is build_repository_claim_audit:
            assert serialized["overall_ok"] is True
        rendered = render(serialized)
        assert rendered
        if not available:
            assert "collection summary is unavailable" in rendered.lower()
        else:
            assert "collection summary is unavailable" not in rendered.lower()
        if build is build_repository_claim_audit:
            legacy = json.loads(json.dumps(serialized))
            del legacy["counts"]["collection_summary_available"]
            assert "collection summary is unavailable" not in render(legacy).lower()
