"""Bind retained publication, quarantine, register and exposure inputs by digest."""

from __future__ import annotations

from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
from typing import Any
from zipfile import ZipFile

from bijux_pollenomics.collection.sources.landclim.publication_rows import (
    RECEIPT_SHA256,
    native_sheet,
    read_publication_rows,
)
from bijux_pollenomics.collection.sources.rootsi import normalize_rootsi_site_metadata
from bijux_pollenomics.collection.sources.rootsi.cells import read_rootsi_cell_review
from bijux_pollenomics.core.filesystem import read_regular_file

from ..rootsi_landclim_overlap import EXPECTED_CANDIDATE_SHA256, verify_candidate_inputs
from .claims import claim_graph
from .roster import bridge_rows, country_table

PINS = {
    "data/landclim/normalized/nordic_pollen_site_sequences.csv": "863de4e75eaba242af105a7fff9b3a7d5267d58fabbf8a6340d41a0bbe9b7284",
    "data/landclim/normalized/nordic_reveals_grid_cells.geojson": "4b5219d18441843651fcc668aca5f8075cc1d07af014f0f1385d79cdecaabf3b",
    "reports/science/source-lineage/rootsi-neotoma-dependence.csv": "b96a5fa20d85a391f8088e7ff088cf7064f1a5e0422eb16289ba6f9a875206e0",
    "data/landclim/raw/landclim_ii_reveals_results.zip": "c585f0691ad95342b8aba083b90fe91dc398f985b6b7fbc19561299389c4fb86",
}
TYPED_MANIFEST = "2e5b5a3a10cec59fc8086c0c99db56bb394e9d1f180bbd5571c1098c262c9179"


def digest(payload: bytes) -> str:
    """Return the identity of the captured bytes."""
    return hashlib.sha256(payload).hexdigest()


def csv_rows(payload: bytes) -> list[dict[str, str]]:
    """Decode retained UTF-8 CSV without interpreting spreadsheet formulas."""
    return list(csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))))


def capture_review_receipt(path: Path, expected_sha256: str) -> bytes:
    """Capture and authenticate the receipt bytes used by the review."""
    payload = read_regular_file(path, max_bytes=65536)
    if digest(payload) != expected_sha256:
        raise ValueError("Review receipt differs from its declared identity")
    return payload


def require_review_receipt_unchanged(path: Path, captured: bytes) -> None:
    """Refuse to report a replacement receipt as the captured source input."""
    if read_regular_file(path, max_bytes=65536) != captured:
        raise ValueError("Review receipt changed during source evaluation")


def native_grid_points(payload: bytes) -> dict[int, tuple[float, float]]:
    """Bind native grid IDs to consistent published points across windows."""
    output: dict[int, tuple[float, float]] = {}
    with ZipFile(io.BytesIO(payload)) as archive:
        for name in archive.namelist():
            if not name.endswith(".csv"):
                continue
            for row in csv_rows(archive.read(name)):
                identifier = row.get("LCGRID_ID", "")
                if not identifier.isdigit() or int(identifier) <= 0:
                    raise ValueError("Native grid identity is missing or invalid")
                try:
                    point = float(row["lonDD"]), float(row["latDD"])
                except ValueError:
                    if row["lonDD"] == row["latDD"] == "#N/A":
                        continue
                    raise ValueError("Native grid point is unsupported") from None
                if not all(math.isfinite(v) for v in point) or not (
                    -180 <= point[0] <= 180 and -90 <= point[1] <= 90
                ):
                    raise ValueError("Native grid point is invalid")
                key = int(identifier)
                if key in output and output[key] != point:
                    raise ValueError(
                        "Native grid identity changes point across windows"
                    )
                output[key] = point
    return output


def workbook_availability(typed_review: Path, workbook_root: Path) -> dict[str, str]:
    """Verify retained workbook bytes, keeping absent material explicitly missing."""
    bundle = read_rootsi_cell_review(
        typed_review, expected_manifest_sha256=TYPED_MANIFEST
    )
    if bundle.accounting["scientifically_admitted_observations"] != 0:
        raise ValueError("Quarantined review unexpectedly admits observations")
    records = json.loads(
        read_regular_file(typed_review / "workbooks.json", max_bytes=1_000_000)
    )
    output = {}
    for row in records:
        member = row["archive_member"]
        path = PurePosixPath(member)
        if (
            len(path.parts) != 2
            or path.parts[0] != "rootsi"
            or path.suffix != ".xls"
            or "\\" in member
            or str(path) != member
            or member in output
        ):
            raise ValueError("Workbook member identity is unsafe or repeated")
        source = workbook_root / member
        if not source.exists() and not source.is_symlink():
            output[member] = "missing_retained_workbook"
            continue
        raw = read_regular_file(source, max_bytes=row["bytes"])
        if len(raw) != row["bytes"] or digest(raw) != row["sha256"]:
            raise ValueError("Retained workbook differs from its typed review owner")
        output[member] = "retained_bytes_verified_observations_unadmitted"
    return output


def collect(
    repository: Path,
    predecessor: Path,
    rootsi_metadata: Path,
    typed_review: Path,
    workbook_root: Path,
    register: Path,
    register_sha256: str,
) -> dict[str, Any]:
    """Construct a source-qualified metadata review without scientific admission."""
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    from ..swedish_register.coverage import coverage

    candidate_root = repository / "data/landclim/review/rootsi-candidate-inputs"
    candidate_manifest = verify_candidate_inputs(candidate_root)
    predecessor_bytes = capture_review_receipt(
        predecessor,
        candidate_manifest["sources"]["publication_inventory"]["receipt_sha256"],
    )
    current_receipt = repository / "data/landclim/raw/landclim_sources.json"
    current_receipt_bytes = capture_review_receipt(current_receipt, RECEIPT_SHA256)
    captured = {}
    for path, expected in PINS.items():
        raw = read_regular_file(repository / path, max_bytes=16_000_000)
        if digest(raw) != expected:
            raise ValueError(f"Publication review input changed: {path}")
        captured[path] = raw
    native = read_publication_rows(repository / "data/landclim/raw", predecessor)
    shapes = json.loads(
        captured["data/landclim/normalized/nordic_reveals_grid_cells.geojson"]
    )
    centres = {}
    for feature in shapes["features"]:
        bounds = [float(x) for x in feature["properties"]["record_id"].split(",")]
        point = ((bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2)
        if point in centres:
            raise ValueError("Retained grid-centre identity repeats")
        centres[point] = feature["properties"]["country"]
    bridge = bridge_rows(
        native,
        csv_rows(captured["data/landclim/normalized/nordic_pollen_site_sequences.csv"]),
        native_grid_points(
            captured["data/landclim/raw/landclim_ii_reveals_results.zip"]
        ),
        centres,
    )
    publication = [
        json.loads(line)
        for line in (candidate_root / "publication-candidates.jsonl")
        .read_text()
        .splitlines()
    ]
    crosswalk = csv_rows((candidate_root / "rootsi-crosswalk.csv").read_bytes())
    rootsi = normalize_rootsi_site_metadata(rootsi_metadata)
    metadata_bytes = read_regular_file(rootsi_metadata, max_bytes=100_000)
    if digest(metadata_bytes) != rootsi[0].source_member_sha256:
        raise ValueError("Rootsi native metadata changed while reading formats")
    root_formats = {
        number: display
        for number, _, display in native_sheet(metadata_bytes, "All metadata")
    }
    availability = workbook_availability(typed_review, workbook_root)
    register_bytes = read_regular_file(register, max_bytes=16_000_000)
    if digest(register_bytes) != register_sha256:
        raise ValueError("First register bytes differ from the requested identity")
    table = pq.read_table(io.BytesIO(register_bytes))
    register_support = coverage(table)
    metadata = json.loads(table.schema.metadata[b"bijux.source_register"])
    if metadata["schema_version"] != "swedish-source-register.v2":
        raise ValueError("Current source-owner dispositions require register v2")
    sample_counts = Counter(
        row["dataset_id"] for row in table.to_pylist() if row["entity_kind"] == "sample"
    )
    owners = {
        row["site_id"] for row in table.to_pylist() if row["entity_kind"] == "site"
    }
    datasets = {
        row["dataset_id"]
        for row in table.to_pylist()
        if row["entity_kind"] == "dataset"
    }
    dependence = csv_rows(
        captured["reports/science/source-lineage/rootsi-neotoma-dependence.csv"]
    )
    exposure = {}
    for row in dependence:
        key = int(row["rootsi_row"])
        if (
            key in exposure
            or row["physical_core_equivalence_admitted"] != "false"
            or row["independent_corroboration_admitted"] != "false"
        ):
            raise ValueError("Prior-exposure identity or scientific posture changed")
        dataset = row["neotoma_dataset_id"]
        exposure[key] = dict(
            row,
            register_site_present=str(row["neotoma_site_id"] in owners).lower(),
            register_dataset_present=str(dataset in datasets).lower(),
            retained_register_sample_rows=str(sample_counts[dataset])
            if dataset in datasets
            else None,
            register_count_scope="source_owned_rows_not_equivalent_endpoints_or_publication_counts",
        )
    graph, counts = claim_graph(
        publication, crosswalk, rootsi, bridge, availability, exposure, root_formats
    )
    for path, raw in captured.items():
        if read_regular_file(repository / path, max_bytes=16_000_000) != raw:
            raise ValueError("Publication review source changed while reading")
    verify_candidate_inputs(candidate_root)
    require_review_receipt_unchanged(predecessor, predecessor_bytes)
    require_review_receipt_unchanged(current_receipt, current_receipt_bytes)
    if read_regular_file(rootsi_metadata, max_bytes=100_000) != metadata_bytes:
        raise ValueError("Rootsi native metadata changed during review")
    return {
        "bridge": bridge,
        "claims": graph,
        "country_table": country_table(bridge),
        "counts": counts,
        "source_sha256": dict(PINS),
        "candidate_closure_sha256": dict(EXPECTED_CANDIDATE_SHA256),
        "native_workbook_sha256": {row.workbook: row.workbook_sha256 for row in native},
        "register_sha256": register_sha256,
        "register_metadata": metadata,
        "register_support": register_support,
        "native_source_rows": len(native),
        "native_rows_by_asset": dict(Counter(r.workbook for r in native)),
        "normalized_source_identities": len(
            {r["normalized_source_id"] for r in bridge if r["normalized_source_id"]}
        ),
        "rootsi_metadata_sha256": digest(
            read_regular_file(rootsi_metadata, max_bytes=100_000)
        ),
        "typed_review_sha256": TYPED_MANIFEST,
        "predecessor_receipt_sha256": digest(predecessor_bytes),
        "receipt_sha256": digest(current_receipt_bytes),
        "claims_are_observations": False,
        "public_release_allowed": False,
        "physical_core_equivalence_admitted": False,
        "released_estimate_contribution_verified": False,
    }
