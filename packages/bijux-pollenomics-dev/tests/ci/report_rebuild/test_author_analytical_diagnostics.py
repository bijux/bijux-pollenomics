"""Negative analytical diagnostics preserve raw dispositions and source boundaries."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import runpy
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.rebuild_reports import InventoryEntry
from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError

REPOSITORY = Path(__file__).absolute().parents[5]
MODULE = (
    Path(__file__).absolute().parents[3]
    / "src/bijux_pollenomics_dev/ci/report_rebuild/scientific_captures/author_analytical_diagnostics.py"
)
GUARD = runpy.run_path(str(MODULE))


def publication() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    values = [
        json.loads((REPOSITORY / name).read_bytes())
        for name in [
            GUARD["PREFIX"] + "report.json",
            GUARD["PREFIX"] + "trace-index.json",
            GUARD["AUTHORITY"],
        ]
    ]
    return values[0], values[1], values[2]


def test_current_compact_negative_diagnostics_without_private_traces() -> None:
    entries = {
        name: InventoryEntry(name, "file", row["bytes"], row["sha256"], row["sha256"])
        for name, row in GUARD["PINS"].items()
        if name.startswith(GUARD["PREFIX"])
    }
    owners = [
        {
            "owner_id": GUARD["OWNER"],
            "role": "retained_source",
            "paths": [GUARD["PREFIX"] + name for name in GUARD["PRODUCTS"]],
        }
    ]
    admitted, evidence = GUARD["validated_author_analytical_capture"](
        REPOSITORY, entries, owners
    )
    assert len(admitted) == 2 and evidence["invalid_raw_compositions"] == 78
    assert (
        evidence["closed_compositions"]
        == evidence["private_trace_payloads_read"]
        == evidence["models_or_scores_executed"]
        == 0
    )
    assert GUARD["validated_author_analytical_capture"](REPOSITORY, {}, []) == ((), {})


def test_full78_raw_rings_and_distinct39_requests() -> None:
    report, index, authority = publication()
    evidence = GUARD["validate_products"](report, index, authority)
    assert (
        evidence["negative_taxon_cells"] == 605
        and evidence["above_one_taxon_cells"] == 29
    )


@pytest.mark.parametrize(
    "case",
    [
        "missing_ring",
        "duplicate_ring",
        "lost_negative",
        "closed_promotion",
        "changed_request",
        "changed_taxon",
        "source_reference",
        "nominal_native",
        "trace_reference",
        "host_execution",
        "prediction_promotion",
        "bool_exit",
        "bool_counter",
    ],
)
def test_changed_population_source_or_scientific_promotion_refuses(case: str) -> None:
    report, index, authority = deepcopy(publication())
    if case == "missing_ring":
        report["ring_dispositions"].pop()
    elif case == "duplicate_ring":
        report["ring_dispositions"][1] = report["ring_dispositions"][0]
    elif case == "lost_negative":
        report["ring_dispositions"][0]["negative_taxon_count"] -= 1
    elif case == "closed_promotion":
        report["ring_dispositions"][0]["status"] = "closed_composition"
    elif case == "changed_request":
        report["request_joins"][0]["analytical_request_sha256"] = report[
            "request_joins"
        ][0]["nominal_request_sha256"]
    elif case == "changed_taxon":
        report["taxa"][0] = "foreign_taxon"
    elif case == "source_reference":
        next(iter(report["scientific_source_refs"].values()))["sha256"] = "0" * 64
    elif case == "nominal_native":
        report["original_nominal"]["native_exit"] = 0
    elif case == "trace_reference":
        index["objects"][0]["sha256"] = "0" * 64
    elif case == "host_execution":
        report["full_run_lra_cached_request_execution"] = True
    elif case == "prediction_promotion":
        report["prediction_compositions_admitted"] = True
    elif case == "bool_counter":
        report["summary"]["refused_requests"] = False
        authority["summary"]["refused_requests"] = False
    else:
        authority["actual_exit"] = False
    with pytest.raises(ReportRebuildError):
        GUARD["validate_products"](report, index, authority)


def test_portable_references_do_not_require_private_objects(tmp_path: Path) -> None:
    from shutil import copyfile

    reports = []
    entries = {
        name: InventoryEntry(name, "file", row["bytes"], row["sha256"], row["sha256"])
        for name, row in GUARD["PINS"].items()
        if name.startswith(GUARD["PREFIX"])
    }
    owners = [
        {
            "owner_id": GUARD["OWNER"],
            "role": "retained_source",
            "paths": [GUARD["PREFIX"] + name for name in GUARD["PRODUCTS"]],
        }
    ]
    for root in (tmp_path / "first", tmp_path / "different" / "second"):
        for name in GUARD["PINS"]:
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            copyfile(REPOSITORY / name, destination)
        _, evidence = GUARD["validated_author_analytical_capture"](
            root, entries, owners
        )
        assert evidence["private_trace_payloads_read"] == 0
        report = json.loads((root / GUARD["PREFIX"] / "report.json").read_bytes())
        for name in ("original_reference", "raw_diagnostics_reference"):
            reference = report[name]
            assert reference["retention_key"] == "sha256:" + reference["sha256"]
            assert reference["access"] == "not_publicly_available"
            assert reference["retention"] == "recorded_outside_git"
            assert "path" not in reference
        reports.append(report)
    assert reports[0] == reports[1]


@pytest.mark.parametrize(
    "mutation", ["path", "digest", "access", "retention", "size", "schema"]
)
def test_portable_reference_rejects_misleading_identity_or_access(
    mutation: str,
) -> None:
    report, index, authority = deepcopy(publication())
    ref = report["raw_diagnostics_reference"]
    if mutation == "schema":
        report["schema_version"] = "author-love-analytical-publication.v1"
    elif mutation == "path":
        ref["path"] = "/local/diagnostics.json"
    elif mutation == "digest":
        ref["sha256"] = "0" * 64
    elif mutation == "access":
        ref["access"] = "public_download"
    elif mutation == "retention":
        ref["retention"] = "available_locally"
    else:
        ref["bytes"] += 1
    with pytest.raises(ReportRebuildError):
        GUARD["validate_products"](report, index, authority)
