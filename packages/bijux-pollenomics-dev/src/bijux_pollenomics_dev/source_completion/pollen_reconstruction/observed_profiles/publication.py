"""Publish private, complete site inventories and native-depth observation peers."""

from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
import html
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ....ci.report_rebuild.contracts import ReportRebuildError
from ...pollen_count_balance.products import csv_bytes as csv_bytes
from .chronology_access import collect_profile_inputs
from .endpoint_products import endpoint_support_svg, event_strips_svg
from .endpoints import review_endpoints
from .historical_policy import classify_occurrences, read_policy
from .historical_reference import compare_reference, read_reference
from .profiles import build_profiles
from .render import svg_bytes, unavailable_events_svg
from .sequence_support import sequence_support

OBSERVATION_FIELDS = (
    "observation_id",
    "sample_id",
    "dataset_id",
    "collection_unit_id",
    "site_id",
    "country_code",
    "variable_id",
    "source_taxon_id",
    "source_reported_name",
    "source_unit",
    "depth",
    "depth_unit",
    "depth_status",
    "source_sample_ordinal",
    "numeric_token",
    "exact_numeric_value",
    "observation_status",
    "same_sample_channel_occurrences",
    "reader_count_status",
    "reader_count_reasons",
    "source_locator",
    "native_source_locator",
    "source_use_status",
    "native_pollen_status",
    "accounting_disposition",
    "terrestrial_denominator",
    "terrestrial_percentage",
    "denominator_admission",
    "effort_basis",
    "reported_source_sums",
    "reporting_protocol",
    "class_admission",
    "age_panel_status",
    "original_rounding_precision",
)


def _destination(root: Path, output: Path) -> Path:
    try:
        return require_absent_artifact_output(
            root, output if output.is_absolute() else root / output
        )
    except ReportRebuildError as error:
        raise ValueError("A new ordinary artifacts directory is required") from error


def publish(
    repository: Path,
    output: Path,
    product: dict[str, Any],
    command: list[str],
    *,
    expected_parent: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Pin prepared private peers to the validated parent inode before writing."""
    root = repository.resolve(strict=True)
    destination = _destination(root, output)
    parent = destination.parent.stat(follow_symlinks=False)
    current_parent = (parent.st_dev, parent.st_ino)
    if expected_parent is not None and current_parent != expected_parent:
        raise ValueError(
            "The validated output parent changed during source preparation"
        )
    expected_parent = current_parent
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    metadata = {
        key: value
        for key, value in product.items()
        if key not in {"observations", "samples", "historical_endpoint_review"}
    }
    metadata.update(
        schema_version="swedish-observed-site-profiles.v1",
        repository_revision=revision,
        revision_scope="repository_HEAD_not_executing_code_or_clean_checkout_attestation",
        command=command,
        output_scope="private_no_public_coordinate_release_or_scientific_admission",
        percent_or_cover_values_computed=False,
        precision_scope="native numeric tokens and documented depth midpoints, not original measurement precision",
    )
    by_site: dict[str, list[dict[str, Any]]] = defaultdict(list)
    samples_by_site: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in product["observations"]:
        by_site[row["site_id"]].append(row)
    for row in product["samples"]:
        samples_by_site[row["site_id"]].append(row)
    peers = {
        "site-inventory.csv": csv_bytes(product["sites"]),
        "sample-depth-inventory.csv": csv_bytes(product["samples"]),
    }
    historical = product.get("historical_endpoint_review")
    if historical is not None:
        metadata["historical_endpoint_review"] = {
            key: value
            for key, value in historical.items()
            if key
            not in {
                "occurrences",
                "source_age_rows",
                "window_witnesses",
                "profile_windows",
                "pairs",
                "sites",
                "sequence_support",
            }
        }
        for name, field in (
            ("historical-cereal-occurrences.csv", "occurrences"),
            ("source-age-records.csv", "source_age_rows"),
            ("endpoint-witnesses.csv", "window_witnesses"),
            ("historical-profile-windows.csv", "profile_windows"),
            ("endpoint-pairs.csv", "pairs"),
            ("historical-site-endpoints.csv", "sites"),
        ):
            peers[name] = csv_bytes(historical[field])
        peers["source-sample-persistence.csv"] = csv_bytes(
            historical["sequence_support"]["sample_profiles"]
        )
        peers["source-window-persistence.csv"] = csv_bytes(
            historical["sequence_support"]["window_profiles"]
        )
        peers["historical-endpoint-support.svg"] = endpoint_support_svg(
            historical,
            {
                "command": command,
                "repository_revision": revision,
                "scope": historical["scope"],
            },
        )
    historical_sites = (
        {row["site_id"]: row for row in historical["sites"]}
        if historical is not None
        else {}
    )
    links = []
    for site in product["sites"]:
        identity = site["site_id"]
        native_id = identity.removeprefix("neotoma:site:")
        if (
            not native_id.isdecimal()
            or str(int(native_id)) != native_id
            or int(native_id) <= 0
        ):
            raise ValueError(
                "A canonical native site ID is required for output placement"
            )
        prefix = f"sites/{native_id}"
        rows = by_site[identity]
        peer_metadata = {
            "site_id": identity,
            "repository_revision": revision,
            "command": command,
            "register_sha256": metadata["source_count_account"]["register_sha256"],
            "source_snapshot_id": metadata["source_count_account"][
                "source_snapshot_id"
            ],
            "units": "literal source pollen units by channel and documented cm depth",
            "support": site,
            "rights": "separately assessed per-source private use; retain manifest authorities",
        }
        if identity in historical_sites:
            peer_metadata["historical_unreviewed_endpoints"] = historical_sites[
                identity
            ]
        peers[prefix + "/observations.csv"] = csv_bytes(
            [{key: row.get(key) for key in OBSERVATION_FIELDS} for row in rows]
        )
        peers[prefix + "/samples.csv"] = csv_bytes(samples_by_site[identity])
        peers[prefix + "/observed.svg"] = svg_bytes(site, rows, peer_metadata)
        peers[prefix + "/status.json"] = (
            json.dumps(peer_metadata, sort_keys=True, indent=2) + "\n"
        ).encode()
        if historical is None:
            peers[prefix + "/cereal-episodes.csv"] = csv_bytes(
                [
                    {
                        "site_id": identity,
                        "status": site["recurrence_status"],
                        "episode_start": None,
                        "episode_end": None,
                        "reason": "No approved cereal definition/reporting/age convention; no farming onset or continuous cultivation inferred",
                    }
                ]
            )
            peers[prefix + "/event-strips.svg"] = unavailable_events_svg(
                site, peer_metadata
            )
        else:
            runs = [
                row
                for row in historical["sequence_support"]["runs"]
                if row["site_id"] == identity
            ]
            peers[prefix + "/cereal-episodes.csv"] = csv_bytes(runs)
            peers[prefix + "/event-strips.svg"] = event_strips_svg(
                site, historical["sequence_support"]["sample_cells"], peer_metadata
            )
            site_witnesses = [
                row
                for row in historical["window_witnesses"]
                if row["site_id"] == identity
            ]
            peers[prefix + "/endpoint-witnesses.csv"] = csv_bytes(
                site_witnesses
                or [
                    {
                        "site_id": identity,
                        "historical_status": "unavailable_no_qualified_source_window",
                        "historical_count": None,
                        "observation_id": None,
                        "reason": historical_sites[identity]["pattern"],
                    }
                ]
            )
        links.append(
            f'<tr><td>{html.escape(identity)} {html.escape(" | ".join(site.get("source_site_names", [])))}</td><td>{site["sample_count"]}</td><td>{html.escape(site["latitude_band"])}</td><td><a href="{prefix}/observed.svg">Depth figure</a></td><td><a href="{prefix}/observations.csv">Observation table</a></td><td><a href="{prefix}/status.json">Support and blockers</a></td></tr>'
        )
    historical_links = (
        '<p>Historical unreviewed endpoint witnesses and source runs are conditional record accounting, not approved cereal classes. <a href="historical-site-endpoints.csv">Site endpoint table</a>; <a href="historical-endpoint-support.svg">Paired source profiles</a>; <a href="source-sample-persistence.csv">Sample support</a>; <a href="source-window-persistence.csv">Window support</a>.</p>'
        if historical is not None
        else ""
    )
    peers["index.html"] = (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Swedish native pollen depth profiles</title>'
        "<h1>Swedish native pollen depth profiles</h1><p>Private source-labelled observations; source sites are not independently verified physical sites. "
        "No approved cereal/open-vegetation crosswalk, original terrestrial denominator, age pooling or vegetation cover is inferred.</p>"
        "<p>Every registered source site remains listed, including unassigned geography and unavailable panels. Source units, explicit zeros and unreported cells remain distinct. "
        "Manifest records command, repository revision, actual scoped authorities, input hashes and support counts.</p>"
        + historical_links
        + "<table><thead><tr><th>Source site</th><th>Samples</th><th>Latitude band</th><th>Figure</th><th>Table</th><th>Status</th></tr></thead><tbody>"
        + "".join(links)
        + "</tbody></table></html>\n"
    ).encode()
    metadata["product_sha256"] = {
        name: sha256(data).hexdigest() for name, data in sorted(peers.items())
    }
    peers["manifest.json"] = (
        json.dumps(metadata, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    ).encode()
    with OwnedTreeWriter(
        destination,
        max_bytes=sum(map(len, peers.values())),
        max_files=len(peers),
        private=True,
        expected_parent=expected_parent,
    ) as writer:
        for name, data in sorted(peers.items()):
            writer.write_bytes(name, data)
        writer.validate_publication_attachment(destination)
    if any((destination / name).stat().st_mode & 0o077 for name in peers):
        raise ValueError("Private observed-profile output modes differ")
    return metadata


def main(argv: list[str] | None = None) -> int:
    """Use licensed count and support owners without requiring LRA eligibility."""
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in (
        "repository",
        "raw-root",
        "normalized-root",
        "register",
        "retained-screen",
        "policy",
        "capture-receipt",
        "public-responses",
        "output",
    ):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--trusted-capture-sha256", required=True)
    parser.add_argument("--historical-records", type=Path)
    parser.add_argument("--historical-lookup", type=Path)
    parser.add_argument("--historical-lookup-sha256", required=True)
    parser.add_argument("--historical-reference", type=Path)
    parser.add_argument("--historical-reference-sha256")
    args = parser.parse_args(argv)
    root = args.repository.resolve(strict=True)
    destination = _destination(root, args.output)
    parent = destination.parent.stat(follow_symlinks=False)
    expected_parent = (parent.st_dev, parent.st_ino)
    manifest_bytes = read_regular_file(
        args.normalized_root / "manifest.json", max_bytes=8 * 1024 * 1024
    )
    source_snapshot = json.loads(manifest_bytes)["source_snapshot_id"]
    lookup_path = (
        args.historical_lookup
        or args.repository
        / "docs/report/source-relations/neotoma/author-taxonomy-candidates/report.json"
    )
    targets, lookup_bytes = read_policy(
        lookup_path, args.historical_lookup_sha256, source_snapshot
    )
    counts, age_access = collect_profile_inputs(
        args.raw_root,
        args.normalized_root,
        args.register,
        args.register_sha256,
        args.retained_screen,
        policy=args.policy,
        capture_receipt=args.capture_receipt,
        trusted_capture_sha256=args.trusted_capture_sha256,
        public_responses=args.public_responses,
        historical_records=args.historical_records,
    )
    if counts["source_snapshot_id"] != source_snapshot:
        raise ValueError("Source identity changed after the historical lookup precheck")
    product = build_profiles(counts)
    historical = review_endpoints(
        counts,
        classify_occurrences(counts, targets),
        age_access["ages"],
        age_access["refusals"],
    )
    historical["sequence_support"] = sequence_support(
        counts, historical["occurrences"], historical["profile_windows"]
    )
    historical["source_use"] = {
        key: value for key, value in age_access.items() if key != "ages"
    }
    historical["lookup_sha256"] = sha256(lookup_bytes).hexdigest()
    historical["reference"] = {"status": "not_compared"}
    archive_bytes = None
    if (
        args.historical_reference is not None
        or args.historical_reference_sha256 is not None
    ):
        if (
            args.historical_reference is None
            or args.historical_reference_sha256 is None
        ):
            raise ValueError(
                "Historical archive and independently reviewed pin must be supplied together"
            )
        if age_access["refusals"]:
            archive_bytes = read_regular_file(
                args.historical_reference, max_bytes=256 * 1024 * 1024
            )
            if sha256(archive_bytes).hexdigest() != args.historical_reference_sha256:
                raise ValueError(
                    "Historical witness archive differs from its declared pin"
                )
            historical["reference"] = {
                "status": "unavailable_current_source_use_refusal",
                "refusals": age_access["refusals"],
                "archive_sha256": sha256(archive_bytes).hexdigest(),
            }
        else:
            reference, archive_bytes = read_reference(
                args.historical_reference, args.historical_reference_sha256
            )
            historical["reference"] = {
                **compare_reference(counts, historical, reference),
                "archive_sha256": sha256(archive_bytes).hexdigest(),
            }
    product["historical_endpoint_review"] = historical
    if read_regular_file(lookup_path, max_bytes=16 * 1024 * 1024) != lookup_bytes:
        raise ValueError("Historical lookup changed during review")
    if archive_bytes is not None:
        archive_path: Path | None = args.historical_reference
        if (
            archive_path is None
            or read_regular_file(archive_path, max_bytes=256 * 1024 * 1024)
            != archive_bytes
        ):
            raise ValueError("Historical witness input changed during review")
    command = [
        "python",
        "-m",
        __spec__.name if __spec__ else __name__,
        *(sys.argv[1:] if argv is None else argv),
    ]
    metadata = publish(
        root, destination, product, command, expected_parent=expected_parent
    )
    print(
        json.dumps(
            {
                "coverage": metadata["coverage"],
                "peer_count": len(metadata["product_sha256"]),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
