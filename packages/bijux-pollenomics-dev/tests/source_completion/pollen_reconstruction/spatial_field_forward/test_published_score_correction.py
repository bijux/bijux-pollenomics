"""Verify the historical table and the separately corrected public product."""

from __future__ import annotations

import csv
from decimal import Decimal, localcontext
import hashlib
import io
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles.numerical_precision import (
    METRICS_SOURCE,
    pollen_deviance_profile_basis,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    score_correction,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.scoring import (
    METRICS,
)

ROOT = Path(__file__).resolve().parents[6]
REPORT = ROOT / "reports/science/pollen-reconstruction/spatial-field-forward"
WORKBOOK_SOURCE = (
    "packages/bijux-pollenomics/src/bijux_pollenomics/collection/intake/workbooks.py"
)
HISTORICAL_WORKBOOK_SHA256 = (
    "8406d8e04a0abe5b3f2505d97b986c34699c2a69f415b9e406aa58f645db0e85"
)


def test_original_and_corrected_public_score_products() -> None:
    """Check every keyed row and both scores and exact printed range arithmetic."""
    original = (REPORT / "scores.csv").read_bytes()
    corrected = (REPORT / "corrected-scores.csv").read_bytes()
    summary = json.loads(
        (REPORT / "corrected-summary.json").read_bytes(), parse_float=Decimal
    )
    assert hashlib.sha256(original).hexdigest() == summary["historical_scores_sha256"]
    assert hashlib.sha256(corrected).hexdigest() == summary["corrected_scores_sha256"]
    current_summary = json.loads(
        (REPORT / "corrected-current-runtime.json").read_bytes(), parse_float=Decimal
    )
    historical_runtime = summary["runtime_owner_sha256"]
    current_runtime = current_summary["runtime_owner_sha256"]
    assert historical_runtime.keys() == current_runtime.keys()
    assert historical_runtime[WORKBOOK_SOURCE] == HISTORICAL_WORKBOOK_SHA256
    for path, digest in current_runtime.items():
        current = (ROOT / path).read_bytes()
        assert hashlib.sha256(current).hexdigest() == digest
        if path == METRICS_SOURCE:
            historical = pollen_deviance_profile_basis(current)
            assert historical is not None
            assert hashlib.sha256(historical).hexdigest() == historical_runtime[path]
        elif path != WORKBOOK_SOURCE:
            assert digest == historical_runtime[path]
    assert current_summary | {"runtime_owner_sha256": historical_runtime} == summary

    def rows(body: bytes) -> dict[tuple[str, str], dict[str, str]]:
        values = list(csv.DictReader(io.StringIO(body.decode(), newline="")))
        indexed = {(r["context_id"], r["family"]): r for r in values}
        assert len(values) == len(indexed) == 54
        return indexed

    old, new = rows(original), rows(corrected)
    assert old.keys() == new.keys()
    prefixes = ("mae", "tv", "hellinger")
    bounds = {prefix + suffix for prefix in prefixes for suffix in ("_lower", "_upper")}
    outside = 0
    outside_rows = set()
    for key, row in new.items():
        before = old[key]
        assert row.keys() == before.keys()
        assert all(row[name] == before[name] for name in row if name not in bounds)
        for metric, prefix in zip(METRICS, prefixes, strict=True):
            point = Decimal(row[metric])
            assert (
                Decimal(row[prefix + "_lower"])
                <= point
                <= Decimal(row[prefix + "_upper"])
            )
            if (
                not Decimal(before[prefix + "_lower"])
                <= point
                <= Decimal(before[prefix + "_upper"])
            ):
                outside += 1
                outside_rows.add(key)
    assert (outside, len(outside_rows)) == (70, 26)
    with localcontext() as ctx:
        ctx.prec = 100
        families = {row["family"]: row for row in summary["summaries"]["families"]}
        for family in families.values():
            for place in family["places"]:
                selected = [
                    r
                    for r in new.values()
                    if r["family"] == family["family"] and r["core"] == place["core"]
                ]
                assert len(selected) == 6
                for metric, prefix in zip(METRICS, prefixes, strict=True):
                    low, high = place["numerical_ranges"][metric]
                    assert (
                        low <= sum(Decimal(r[prefix + "_lower"]) for r in selected) / 6
                    )
                    assert (
                        sum(Decimal(r[prefix + "_upper"]) for r in selected) / 6 <= high
                    )
            for metric in METRICS:
                low, high = family["equal_place"]["numerical_ranges"][metric]
                assert (
                    low
                    <= sum(p["numerical_ranges"][metric][0] for p in family["places"])
                    / 3
                )
                assert (
                    sum(p["numerical_ranges"][metric][1] for p in family["places"]) / 3
                    <= high
                )
        for comparison in summary["summaries"]["pairwise"]:
            a, b = (
                families[comparison[k]]["equal_place"]
                for k in ("first_family", "second_family")
            )
            for metric, detail in comparison["metrics"].items():
                low, high = detail["numerical_difference_range"]
                assert (
                    low
                    <= a["numerical_ranges"][metric][0]
                    - b["numerical_ranges"][metric][1]
                )
                assert (
                    a["numerical_ranges"][metric][1] - b["numerical_ranges"][metric][0]
                    <= high
                )
                if low <= 0 <= high:
                    assert detail["resolution"] == "numerically_unresolved"


def test_original_source_packets_reproduce_the_corrected_product() -> None:
    """Exercise both original packets when the authorized source store is selected."""
    names = ("BIJUX_SOURCE_ROOT", "BIJUX_SPATIAL_PREDICTION", "BIJUX_SPATIAL_RESULT")
    if any(not os.environ.get(name) for name in names):
        pytest.skip("original spatial packets and source store not selected")
    source_root, prediction, result = (Path(os.environ[name]) for name in names)
    table, summary = score_correction.reconcile(ROOT, source_root, prediction, result)
    assert table.encode() == (REPORT / "corrected-scores.csv").read_bytes()
    replay = json.loads((REPORT / "corrected-current-runtime.json").read_bytes())
    assert json.loads(json.dumps(summary)) == replay
