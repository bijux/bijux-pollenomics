from __future__ import annotations

from collections.abc import Iterable, Mapping
import copy
from dataclasses import dataclass, replace
from datetime import date
import hashlib
import json
from pathlib import Path

from ....core.files import write_json
from ....core.filesystem import OwnedTreeWriter, read_regular_file
from ....core.owned_tree import build_staging_output_dir
from ....core.text import clean_optional_text
from ...contracts.artifacts import NEOTOMA_POINT_CSV, NEOTOMA_POINT_GEOJSON
from ...exports.context_points import (
    write_context_points_csv,
    write_context_points_geojson,
)
from ..boundaries.store import load_repository_country_boundaries
from .archive import (
    build_neotoma_download_archive_parts as build_neotoma_download_archive_parts_from_archive,
)
from .archive import (
    write_neotoma_download_archive as write_neotoma_download_archive_to_dir,
)
from .client import _unique_json_members, positive_native_id
from .client import (
    build_neotoma_bbox_geojson as build_neotoma_bbox_geojson_from_client,
)
from .client import (
    extract_neotoma_download_dataset_ids as extract_neotoma_download_dataset_ids_from_client,
)
from .client import (
    fetch_neotoma_api_payload as fetch_neotoma_api_payload_from_client,
)
from .client import (
    fetch_neotoma_api_rows as fetch_neotoma_api_rows_from_client,
)
from .client import (
    fetch_neotoma_dataset_download_row as fetch_neotoma_dataset_download_row_from_client,
)
from .client import (
    fetch_neotoma_dataset_download_rows as fetch_neotoma_dataset_download_rows_from_client,
)
from .client import (
    fetch_neotoma_dataset_inventory_rows as fetch_neotoma_dataset_inventory_rows_from_client,
)
from .client import (
    fetch_neotoma_dataset_response as fetch_neotoma_dataset_response_from_client,
)
from .client import (
    fetch_neotoma_dataset_responses as fetch_neotoma_dataset_responses_from_client,
)
from .client import fetch_neotoma_json as fetch_json
from .client import (
    neotoma_download_dataset_id as neotoma_download_dataset_id_from_client,
)
from .client import (
    validate_neotoma_download_coverage as validate_neotoma_download_coverage_from_client,
)
from .context_points import normalize_neotoma_rows
from .country import classify_neotoma_site_country
from .flat_count_precision import check_flat_count_tokens
from .flat_site_precision import check_flat_site_tokens
from .publication.collection import CollectionTreeWriter
from .publication.ownership import publish_owned_source_tree
from .review import write_neotoma_review_outputs
from .site_inventory import (
    build_neotoma_site_rows_from_downloads,
    build_neotoma_site_snapshot_rows,
)
from .site_inventory.source_projection import require_download_chronology_populations
from .source_ownership.request_receipt import build_request_receipt
from .source_ownership.request_reconciliation import reconcile_request_batches
from .source_ownership.response_archive import encode_responses

# Neotoma bbox searches drop valid Nordic sites when paginated in smaller chunks.
# Keep the inventory query large enough to fit in one response under current coverage.
NEOTOMA_INVENTORY_QUERY_LIMIT = 400
NEOTOMA_DATA_URL = "https://api.neotomadb.org/v2.0/data"
NEOTOMA_DATASETTYPE = "pollen"
NEOTOMA_INVENTORY_ENDPOINT = "datasets"
NEOTOMA_REQUEST_TIMEOUT_SECONDS = 90.0
NEOTOMA_DOWNLOAD_WORKERS = 16
NEOTOMA_API_RETRIES = 5
NEOTOMA_DOWNLOAD_RETRIES = 5
NEOTOMA_DOWNLOAD_ROWS_PER_PART = 25
NEOTOMA_DOWNLOAD_ARCHIVE_DIRNAME = "neotoma_pollen_dataset_downloads"


@dataclass(frozen=True)
class NeotomaDataReport:
    output_dir: Path
    point_count: int
    raw_path: Path
    normalized_csv_path: Path
    normalized_geojson_path: Path


def fetch_neotoma_pollen_rows(
    bbox: tuple[float, float, float, float],
    country_boundaries: Mapping[str, Mapping[str, object]],
) -> list[dict[str, object]]:
    """Download and summarize Nordic Neotoma pollen sites from full dataset records."""
    inventory_rows = fetch_neotoma_dataset_inventory_rows(bbox)
    matched_inventory_rows = filter_neotoma_dataset_inventory_rows(
        inventory_rows,
        bbox=bbox,
        country_boundaries=country_boundaries,
    )
    batches = fetch_neotoma_dataset_response_batches(
        extract_neotoma_dataset_ids(matched_inventory_rows)
    )
    dispositions = reconcile_request_batches(matched_inventory_rows, batches)
    if any(item["status"] != "accepted" for item in dispositions):
        raise ValueError("Neotoma site summary has unresolved selected source owners")
    accepted = [
        batches[item["dataset_id"]][0]
        for item in dispositions
        if item["status"] == "accepted"
    ]
    require_download_chronology_populations(accepted)
    return build_neotoma_site_rows_from_downloads(accepted)


def fetch_neotoma_dataset_inventory_rows(
    bbox: tuple[float, float, float, float],
) -> list[dict[str, object]]:
    """Fetch short pollen dataset inventory rows for the Nordic bounding box."""
    return fetch_neotoma_dataset_inventory_rows_from_client(
        bbox=bbox,
        fetch_neotoma_api_rows_fn=fetch_neotoma_api_rows,
    )


def fetch_neotoma_dataset_download_rows(
    dataset_ids: Iterable[int],
) -> list[dict[str, object]]:
    """Fetch full Neotoma dataset downloads for each matched dataset identifier."""
    return fetch_neotoma_dataset_download_rows_from_client(
        dataset_ids,
        download_workers=NEOTOMA_DOWNLOAD_WORKERS,
        fetch_neotoma_dataset_download_row_fn=fetch_neotoma_dataset_download_row,
        validate_neotoma_download_coverage_fn=validate_neotoma_download_coverage,
    )


def fetch_neotoma_dataset_response_batches(
    dataset_ids: Iterable[int],
) -> dict[int, list[dict[str, object]]]:
    """Retain decoded responses under the IDs used to request them."""

    def fetch_response(identity: int) -> list[dict[str, object]]:
        return fetch_neotoma_dataset_response_from_client(
            identity,
            fetch_json_fn=fetch_json,
            neotoma_data_url=NEOTOMA_DATA_URL,
            request_timeout_seconds=NEOTOMA_REQUEST_TIMEOUT_SECONDS,
            download_retries=NEOTOMA_DOWNLOAD_RETRIES,
        )

    return fetch_neotoma_dataset_responses_from_client(
        dataset_ids,
        download_workers=NEOTOMA_DOWNLOAD_WORKERS,
        fetch_response_fn=fetch_response,
    )


def fetch_neotoma_dataset_download_row(dataset_id: int) -> list[dict[str, object]]:
    """Fetch one full Neotoma dataset download with bounded retries."""
    return fetch_neotoma_dataset_download_row_from_client(
        dataset_id,
        fetch_json_fn=fetch_json,
        neotoma_data_url=NEOTOMA_DATA_URL,
        request_timeout_seconds=NEOTOMA_REQUEST_TIMEOUT_SECONDS,
        download_retries=NEOTOMA_DOWNLOAD_RETRIES,
    )


def validate_neotoma_download_coverage(
    requested_dataset_ids: Iterable[int],
    download_rows: Iterable[Mapping[str, object]],
) -> None:
    """Raise when a requested Neotoma dataset is absent from the collected download payloads."""
    validate_neotoma_download_coverage_from_client(
        requested_dataset_ids,
        (dict(row) for row in download_rows),
        extract_neotoma_download_dataset_ids_fn=extract_neotoma_download_dataset_ids,
    )


def extract_neotoma_download_dataset_ids(
    download_rows: Iterable[Mapping[str, object]],
) -> list[int]:
    """Extract unique dataset identifiers from full Neotoma dataset download payloads."""
    return extract_neotoma_download_dataset_ids_from_client(
        (dict(row) for row in download_rows),
        clean_optional_text_fn=clean_optional_text,
    )


def neotoma_download_dataset_id(download_row: object) -> int | None:
    """Read one dataset identifier from a full Neotoma dataset download payload."""
    return neotoma_download_dataset_id_from_client(
        download_row, clean_optional_text_fn=clean_optional_text
    )


def fetch_neotoma_api_rows(
    endpoint: str, extra_params: dict[str, str] | None = None
) -> list[object]:
    """Fetch all rows from one Neotoma data endpoint with stable chunked pagination."""
    return fetch_neotoma_api_rows_from_client(
        endpoint,
        extra_params=extra_params,
        fetch_neotoma_api_payload_fn=fetch_neotoma_api_payload,
        neotoma_datasettype=NEOTOMA_DATASETTYPE,
        neotoma_limit=NEOTOMA_INVENTORY_QUERY_LIMIT,
    )


def fetch_neotoma_api_payload(
    endpoint: str, *, params: dict[str, str]
) -> dict[str, object]:
    """Fetch one Neotoma API payload with bounded retries for transient HTTP failures."""
    return fetch_neotoma_api_payload_from_client(
        endpoint,
        params=params,
        fetch_json_fn=fetch_json,
        neotoma_data_url=NEOTOMA_DATA_URL,
        request_timeout_seconds=NEOTOMA_REQUEST_TIMEOUT_SECONDS,
        api_retries=NEOTOMA_API_RETRIES,
    )


def build_neotoma_bbox_geojson(bbox: tuple[float, float, float, float]) -> str:
    """Return a GeoJSON polygon string suitable for Neotoma's `loc` query parameter."""
    return build_neotoma_bbox_geojson_from_client(bbox)


def filter_neotoma_dataset_inventory_rows(
    rows: Iterable[dict[str, object]],
    bbox: tuple[float, float, float, float],
    country_boundaries: Mapping[str, Mapping[str, object]],
) -> list[dict[str, object]]:
    """Keep only short inventory rows whose site geometry resolves to a tracked Nordic country."""
    filtered_rows: list[dict[str, object]] = []
    for item in rows:
        site = item.get("site")
        if not isinstance(site, dict):
            continue
        if not classify_neotoma_site_country(
            site, bbox=bbox, country_boundaries=country_boundaries
        ):
            continue
        filtered_rows.append(copy.deepcopy(item))
    return filtered_rows


def extract_neotoma_dataset_ids(rows: Iterable[dict[str, object]]) -> list[int]:
    """Extract unique dataset identifiers from short Neotoma dataset inventory rows."""
    dataset_ids: set[int] = set()
    for item in rows:
        site = item.get("site")
        if not isinstance(site, dict):
            raise ValueError("Neotoma inventory dataset owner is missing or invalid")
        datasets = site.get("datasets")
        if not isinstance(datasets, list):
            raise ValueError("Neotoma inventory datasets must be an explicit list")
        for dataset in datasets:
            if not isinstance(dataset, dict):
                raise ValueError("Neotoma inventory dataset entry must be an object")
            dataset_ids.add(positive_native_id(dataset.get("datasetid")))
    return sorted(dataset_ids)


def build_neotoma_download_archive_parts(
    download_rows: Iterable[Mapping[str, object]],
    *,
    rows_per_part: int = NEOTOMA_DOWNLOAD_ROWS_PER_PART,
) -> list[dict[str, object]]:
    """Split large Neotoma download payloads into stable part files."""
    return build_neotoma_download_archive_parts_from_archive(
        download_rows,
        rows_per_part=rows_per_part,
        extract_neotoma_download_dataset_ids_fn=extract_neotoma_download_dataset_ids,
    )


def write_neotoma_download_archive(
    raw_dir: Path,
    *,
    requested_dataset_ids: Iterable[int],
    downloaded_dataset_ids: Iterable[int],
    download_rows: Iterable[Mapping[str, object]],
    rows_per_part: int = NEOTOMA_DOWNLOAD_ROWS_PER_PART,
    writer: OwnedTreeWriter | None = None,
    selected_inventory_sha256: str | None = None,
    request_bound: bool = False,
    request_response_sha256: str | None = None,
) -> Path:
    """Write the full Neotoma dataset downloads into a chunked archive directory."""
    return write_neotoma_download_archive_to_dir(
        raw_dir,
        writer=writer,
        selected_inventory_sha256=selected_inventory_sha256,
        request_bound=request_bound,
        request_response_sha256=request_response_sha256,
        requested_dataset_ids=requested_dataset_ids,
        downloaded_dataset_ids=downloaded_dataset_ids,
        download_rows=download_rows,
        rows_per_part=rows_per_part,
        neotoma_data_url=NEOTOMA_DATA_URL,
        neotoma_datasettype=NEOTOMA_DATASETTYPE,
        neotoma_download_archive_dirname=NEOTOMA_DOWNLOAD_ARCHIVE_DIRNAME,
        neotoma_download_archive_label=f"raw/{NEOTOMA_DOWNLOAD_ARCHIVE_DIRNAME}",
        extract_neotoma_download_dataset_ids_fn=extract_neotoma_download_dataset_ids,
    )


def collect_neotoma_data(
    output_root: Path,
    country_boundaries: Mapping[str, Mapping[str, object]],
    bbox: tuple[float, float, float, float],
) -> NeotomaDataReport:
    """Publish one complete collection to an absent output directory.

    Recollection creates a separate source epoch. Existing source or derived
    trees and interrupted staging remain available for explicit reconciliation.
    """
    final = Path(output_root).absolute()
    if any(path.is_symlink() for path in (final, *final.parents)):
        raise ValueError("Neotoma collection cannot use symlink output paths")
    if final != final.resolve(strict=False):
        raise ValueError("Neotoma collection output must use its physical path")
    if final.exists():
        raise FileExistsError(f"Neotoma collection output already exists: {final}")
    final.parent.mkdir(parents=True, exist_ok=True)
    staging = build_staging_output_dir(final)
    writer = CollectionTreeWriter(staging)
    with writer:
        report = _collect_neotoma_data_into_dir(
            staging, country_boundaries, bbox, writer=writer
        )
        writer.seal()
        publish_owned_source_tree(
            writer, staging=staging, final=final, validate=writer.validate
        )
    return replace(
        report,
        output_dir=final,
        raw_path=final / report.raw_path.relative_to(staging),
        normalized_csv_path=final / report.normalized_csv_path.relative_to(staging),
        normalized_geojson_path=final
        / report.normalized_geojson_path.relative_to(staging),
    )


def _collect_neotoma_data_into_dir(
    output_root: Path,
    country_boundaries: Mapping[str, Mapping[str, object]],
    bbox: tuple[float, float, float, float],
    *,
    writer: OwnedTreeWriter,
) -> NeotomaDataReport:
    """Build only within the source owner's exclusively created staging tree."""
    raw_dir = output_root / "raw"

    inventory_rows = fetch_neotoma_dataset_inventory_rows(bbox)
    matched_inventory_rows = filter_neotoma_dataset_inventory_rows(
        inventory_rows,
        bbox=bbox,
        country_boundaries=country_boundaries,
    )
    dataset_ids = extract_neotoma_dataset_ids(matched_inventory_rows)
    batches = fetch_neotoma_dataset_response_batches(dataset_ids)
    dispositions = reconcile_request_batches(matched_inventory_rows, batches)
    matched_ids = [
        item["dataset_id"]
        for item in dispositions
        if "dataset_id" in item and item["request_capture"]["strict_archive_eligible"]
    ]
    download_rows = [batches[identity][0] for identity in matched_ids]
    accepted_downloads = [
        batches[item["dataset_id"]][0]
        for item in dispositions
        if item["status"] == "accepted"
    ]
    matched_id_set = set(matched_ids)
    exceptional_batches = {
        identity: batches[identity]
        for identity in dataset_ids
        if identity not in matched_id_set
    }
    rows = build_neotoma_site_rows_from_downloads(accepted_downloads)
    require_download_chronology_populations(accepted_downloads)
    if any("count_availability_schema" in row for row in rows):
        raise ValueError("Neotoma collection has unavailable sample or taxon counts")

    inventory_path = raw_dir / "neotoma_pollen_dataset_inventory.json"
    inventory_payload = {
        "generated_on": str(date.today()),
        "source": "Neotoma",
        "endpoint": f"{NEOTOMA_DATA_URL}/{NEOTOMA_INVENTORY_ENDPOINT}",
        "datasettype": NEOTOMA_DATASETTYPE,
        "loc": build_neotoma_bbox_geojson(bbox),
        "queried_row_count": len(inventory_rows),
        "retained_row_count": len(matched_inventory_rows),
        "retained_dataset_count": len(dataset_ids),
        "rows": inventory_rows,
        "retained_rows": matched_inventory_rows,
    }
    inventory_bytes = json.dumps(
        inventory_payload, indent=2, ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    write_json(inventory_path, inventory_payload, writer=writer)
    inventory_digest = hashlib.sha256(inventory_bytes).hexdigest()
    response_name = "neotoma_selected_request_responses.json"
    response_bytes = encode_responses(exceptional_batches)
    writer.write_bytes(f"raw/{response_name}", response_bytes)
    archive_manifest = write_neotoma_download_archive(
        raw_dir,
        selected_inventory_sha256=inventory_digest,
        requested_dataset_ids=matched_ids,
        downloaded_dataset_ids=matched_ids,
        download_rows=download_rows,
        request_bound=True,
        request_response_sha256=hashlib.sha256(response_bytes).hexdigest(),
        writer=writer,
    )
    receipt = build_request_receipt(
        inventory_bytes,
        read_regular_file(archive_manifest, max_bytes=16 * 1024 * 1024),
        response_bytes,
        download_rows,
    )
    write_json(
        raw_dir / "neotoma_selected_download_dispositions.json", receipt, writer=writer
    )
    from .compact_source import COMPACT_INVENTORY_SCHEMA, compact_source_binding
    from .production import load_validated_neotoma_raw_archive

    _, source_snapshot_id = load_validated_neotoma_raw_archive(
        archive_manifest.parent.absolute()
    )
    raw_path = raw_dir / "neotoma_pollen_sites.json"
    write_json(
        raw_path,
        {
            "generated_on": str(date.today()),
            "source": "Neotoma",
            "schema_version": COMPACT_INVENTORY_SCHEMA,
            "datasettype": NEOTOMA_DATASETTYPE,
            "site_count": len(rows),
            "dataset_count": len(accepted_downloads),
            "source_authority": compact_source_binding(source_snapshot_id),
            "rows": build_neotoma_site_snapshot_rows(rows),
        },
        writer=writer,
    )
    records = normalize_neotoma_rows(
        rows, bbox=bbox, country_boundaries=country_boundaries
    )
    normalized_csv_path = NEOTOMA_POINT_CSV.source_path_under(output_root)
    normalized_geojson_path = NEOTOMA_POINT_GEOJSON.source_path_under(output_root)
    write_context_points_csv(normalized_csv_path, records, writer=writer)
    write_context_points_geojson(normalized_geojson_path, records, writer=writer)
    write_neotoma_review_outputs(output_root, rows=rows, records=records, writer=writer)

    return NeotomaDataReport(
        output_dir=output_root,
        point_count=len(records),
        raw_path=raw_path,
        normalized_csv_path=normalized_csv_path,
        normalized_geojson_path=normalized_geojson_path,
    )


def materialize_neotoma_repository_surfaces(
    data_root: Path, *, legacy_snapshot_sha256: str | None = None
) -> NeotomaDataReport:
    """Refresh surfaces from a bound source or an explicitly pinned legacy snapshot.

    A caller-supplied legacy digest identifies the bytes to use; it does not
    authenticate original acquisition, source rights, or scientific admission.
    """
    data_root = Path(data_root)
    output_root = data_root / "neotoma"
    raw_path = output_root / "raw" / "neotoma_pollen_sites.json"
    content_bytes = read_regular_file(raw_path, max_bytes=512 * 1024 * 1024)
    content = content_bytes.decode("utf-8")
    payload = json.loads(content, object_pairs_hook=_unique_json_members)
    from .compact_source import COMPACT_INVENTORY_SCHEMA, validate_compact_source

    schema = payload.get("schema_version")
    if schema == COMPACT_INVENTORY_SCHEMA:
        validate_compact_source(
            raw_path.absolute(),
            (raw_path.parent / NEOTOMA_DOWNLOAD_ARCHIVE_DIRNAME).absolute(),
            expected_content=content_bytes,
        )
    else:
        if schema is not None or "source_authority" in payload:
            raise ValueError("Neotoma compact inventory schema is unavailable")
        manifest_path = (
            raw_path.parent / NEOTOMA_DOWNLOAD_ARCHIVE_DIRNAME / "manifest.json"
        )
        if manifest_path.is_file():
            archive_manifest = json.loads(
                manifest_path.read_text(encoding="utf-8"),
                object_pairs_hook=_unique_json_members,
            )
            if (
                archive_manifest.get("request_bound_archive")
                == "neotoma-request-bound.v2"
            ):
                raise ValueError("Neotoma compact source authority is unavailable")
        if legacy_snapshot_sha256 != hashlib.sha256(content_bytes).hexdigest():
            raise ValueError(
                "Neotoma legacy compact inventory requires its pinned SHA-256"
            )
    check_flat_site_tokens(content, payload)
    check_flat_count_tokens(content, payload)
    raw_rows = payload.get("rows", [])
    if not isinstance(raw_rows, list):
        raise ValueError(f"Neotoma raw inventory must contain a row list: {raw_path}")
    rows = [row for row in raw_rows if isinstance(row, dict)]
    country_boundaries = load_repository_country_boundaries(data_root)
    records = normalize_neotoma_rows(
        rows,
        bbox=(4.0, 54.0, 35.0, 72.0),
        country_boundaries=country_boundaries,
    )
    normalized_csv_path = NEOTOMA_POINT_CSV.path_under(data_root)
    normalized_geojson_path = NEOTOMA_POINT_GEOJSON.path_under(data_root)
    if read_regular_file(raw_path, max_bytes=512 * 1024 * 1024) != content_bytes:
        raise ValueError("Neotoma compact inventory changed before publication")
    normalized_csv_path.parent.mkdir(parents=True, exist_ok=True)
    write_context_points_csv(normalized_csv_path, records)
    write_context_points_geojson(normalized_geojson_path, records)
    write_neotoma_review_outputs(output_root, rows=rows, records=records)
    return NeotomaDataReport(
        output_dir=output_root,
        point_count=len(records),
        raw_path=raw_path,
        normalized_csv_path=normalized_csv_path,
        normalized_geojson_path=normalized_geojson_path,
    )


__all__ = [
    "NEOTOMA_API_RETRIES",
    "NEOTOMA_DATASETTYPE",
    "NEOTOMA_DATA_URL",
    "NEOTOMA_DOWNLOAD_ARCHIVE_DIRNAME",
    "NEOTOMA_DOWNLOAD_RETRIES",
    "NEOTOMA_DOWNLOAD_ROWS_PER_PART",
    "NEOTOMA_DOWNLOAD_WORKERS",
    "NEOTOMA_INVENTORY_ENDPOINT",
    "NEOTOMA_INVENTORY_QUERY_LIMIT",
    "NEOTOMA_REQUEST_TIMEOUT_SECONDS",
    "NeotomaDataReport",
    "build_neotoma_bbox_geojson",
    "build_neotoma_download_archive_parts",
    "build_neotoma_site_rows_from_downloads",
    "build_neotoma_site_snapshot_rows",
    "classify_neotoma_site_country",
    "collect_neotoma_data",
    "extract_neotoma_dataset_ids",
    "extract_neotoma_download_dataset_ids",
    "fetch_neotoma_api_payload",
    "fetch_neotoma_api_rows",
    "fetch_neotoma_dataset_download_row",
    "fetch_neotoma_dataset_download_rows",
    "fetch_neotoma_dataset_inventory_rows",
    "fetch_neotoma_pollen_rows",
    "filter_neotoma_dataset_inventory_rows",
    "materialize_neotoma_repository_surfaces",
    "neotoma_download_dataset_id",
    "normalize_neotoma_rows",
    "validate_neotoma_download_coverage",
    "write_neotoma_download_archive",
]
