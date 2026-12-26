BASELINE_SCHEMA_VERSION = "neotoma-refresh-baseline.v1"
REFRESH_REVIEW_SCHEMA_VERSION = "neotoma-refresh-review.v1"

REQUIRED_BASELINE_PATHS = {
    "identity": (
        "source_snapshot_id",
        "raw_generated_on",
        "build_id",
        "relational_materialization_sha256",
        "compact_sha256",
        "lineage_sha256",
    ),
    "schemas": (
        "relational_snapshot",
        "relational_manifest",
        "compact_lineage",
        "upstream_archive_contract.source",
        "upstream_archive_contract.endpoint_template",
        "upstream_archive_contract.datasettype",
        "upstream_archive_contract.part_count",
        "surfaces",
    ),
    "counts": (
        "raw_download_rows",
        "raw_archive_parts",
        "raw_requested_datasets",
        "raw_downloaded_datasets",
        "compact_records",
    ),
    "input_artifacts": (
        "raw_archive.path",
        "raw_archive.manifest_sha256",
        "raw_archive.part_sha256",
        "relational_detail.path",
        "relational_detail.materialization_sha256",
        "compact_site_layer.path",
        "compact_site_layer.sha256",
        "compact_lineage.path",
        "compact_lineage.sha256",
    ),
}
