"""Publish a private, source-qualified whole-site chronology review."""

from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import subprocess
import sys
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    require_neotoma_point_age,
)
from bijux_pollenomics.core.filesystem import OwnedTreeWriter, read_regular_file

from ...ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...ci.report_rebuild.contracts import ReportRebuildError
from ..swedish_source_use.neotoma_json import decode_neotoma_source, native_json_text
from .chronology import require_independent_radiocarbon_control, varve_anchor_scenario
from .periods import period_design_digest, period_gains
from .records import build_records
from .render import age_depth_svg, index_html
from .source import SourceReview, capture_source_review


def _digest(value: bytes) -> str:
    return sha256(value).hexdigest()


def _csv(rows: list[dict[str, Any]], fields: tuple[str, ...]) -> bytes:
    stream = StringIO(newline="")
    writer = csv.DictWriter(
        stream, fieldnames=fields, extrasaction="raise", lineterminator="\n"
    )
    writer.writeheader()
    for row in rows:
        if set(row) != set(fields):
            raise ValueError("CSV row does not match its declared schema")
        if any(
            isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@"))
            for value in row.values()
        ):
            raise ValueError("Source text is unsafe for spreadsheet CSV")
        writer.writerow(row)
    return stream.getvalue().encode("utf-8")


def _json(value: Any) -> bytes:
    return (native_json_text(value) + "\n").encode("utf-8")


def _scenario_controls() -> dict[str, Any]:
    """Exercise scenario boundaries without presenting them as real dates."""
    first = varve_anchor_scenario(100, [0, 4, 9], [0, 0, 1])
    shifted = varve_anchor_scenario(125, [0, 4, 9], [0, 0, 1])
    try:
        varve_anchor_scenario(100, [0, 4], [0, None])
    except ValueError as error:
        missing_year = str(error)
    else:
        raise ValueError("Unknown missing-year scenario did not refuse")
    try:
        require_independent_radiocarbon_control(
            source_kind="interpolated_sample_age",
            native_lab_number="synthetic",
            material="synthetic",
        )
    except ValueError as error:
        interpolated = str(error)
    else:
        raise ValueError("Interpolated sample age was accepted as a lab date")
    boundaries: dict[str, Any] = {"zero_bp": require_neotoma_point_age(0)}
    for label, value in (("negative_bp", -1), ("missing", None)):
        try:
            require_neotoma_point_age(value)
        except ValueError as error:
            boundaries[label] = str(error)
        else:
            raise ValueError("Invalid point-age boundary did not refuse")
    return {
        "scope": "Synthetic controls only; not an anchor, dated sample or scientific selection.",
        "varve": {
            "anchor_100": first,
            "anchor_125": shifted,
            "shift_per_point": [b - a for a, b in zip(first, shifted, strict=True)],
            "unknown_correction_refusal": missing_year,
        },
        "interpolated_radiocarbon_refusal": interpolated,
        "point_age_boundary": boundaries,
    }


def build_products(records: dict[str, Any]) -> dict[str, bytes]:
    """Render private tables, source evidence and one age-depth panel per site."""
    sites = records["sites"]
    samples = records["samples"]
    site_rows = [
        {
            "site_id": site["site_id"],
            "source_site_names": " / ".join(site["source_site_names"]),
            "source_datasets": " | ".join(site["datasets"]),
            "source_units": " | ".join(site["units"]),
            "whole_loss_samples": site["sample_count"],
            "screen_candidates_before": 0,
            "screen_candidates_after": 0,
            "approved_calendar_placeable_levels": 0,
            "new_scientific_decisions": 0,
            "newly_dated_samples": site["recovery_dispositions"]["newly_dated"],
            "ambiguous_admissible_calendar_assignments": site["recovery_dispositions"][
                "ambiguous_admissible_calendar_assignments"
            ],
            "unresolved_calendar_support": site["recovery_dispositions"][
                "unresolved_calendar_support"
            ],
            "source_label_match_count": site["source_label_match_count"],
            "permitted_source_label_match_count": site[
                "permitted_source_label_match_count"
            ],
            "count_refused_samples": site["count_refused_samples"],
            "chronology_refused_samples": site["chronology_refused_samples"],
            "reviewed_depth_scope_counts": native_json_text(
                site["reviewed_depth_scope_counts"]
            ),
            "scientific_chronology_selection": "not_supplied",
            "reporting_completeness": "not_established",
        }
        for site in sites
    ]
    sample_rows = []
    label_rows = []
    for sample in samples:
        owner = {
            field: sample[field]
            for field in ("site_id", "collection_unit_id", "dataset_id", "sample_id")
        }
        sample_rows.append(
            {
                **owner,
                "count_use_status": sample["count_use_status"],
                "metadata_use_status": sample["metadata_use_status"],
                "chronology_use_status": sample["chronology_use_status"],
                "chronology_refusal_reason": sample["chronology_refusal_reason"],
                "count_source_support": native_json_text(
                    sample["count_source_support"]
                ),
                "reviewed_depth_scope": sample["reviewed_depth_scope"],
                "chronology_source_support": native_json_text(
                    sample["chronology_source_support"]
                ),
                "source_age_claims": native_json_text(sample["source_age_claims"]),
                "source_label_match_count": sample["source_label_match_count"],
                "reporting_completeness": "not_established",
                "scientific_chronology_selection": "not_supplied",
                "recovery_disposition": sample["recovery_disposition"],
            }
        )
        for label in sample["source_label_matches"] or []:
            label_rows.append({**owner, **label})
    site_fields = (
        "site_id",
        "source_site_names",
        "source_datasets",
        "source_units",
        "whole_loss_samples",
        "screen_candidates_before",
        "screen_candidates_after",
        "approved_calendar_placeable_levels",
        "new_scientific_decisions",
        "newly_dated_samples",
        "ambiguous_admissible_calendar_assignments",
        "unresolved_calendar_support",
        "source_label_match_count",
        "permitted_source_label_match_count",
        "count_refused_samples",
        "chronology_refused_samples",
        "reviewed_depth_scope_counts",
        "scientific_chronology_selection",
        "reporting_completeness",
    )
    sample_fields = (
        "site_id",
        "collection_unit_id",
        "dataset_id",
        "sample_id",
        "count_use_status",
        "metadata_use_status",
        "chronology_use_status",
        "chronology_refusal_reason",
        "count_source_support",
        "reviewed_depth_scope",
        "chronology_source_support",
        "source_age_claims",
        "source_label_match_count",
        "reporting_completeness",
        "scientific_chronology_selection",
        "recovery_disposition",
    )
    label_fields = (
        "site_id",
        "collection_unit_id",
        "dataset_id",
        "sample_id",
        "observation_id",
        "source_label",
        "source_element",
        "source_element_type",
        "source_unit",
        "source_value",
        "native_pollen_status",
        "source_locator",
        "source_payload_sha256",
        "source_variable_id",
        "numeric_status",
    )
    period_rows = period_gains(records)
    period_fields = (
        "period",
        "younger_bp",
        "older_bp",
        "unit",
        "boundary_convention",
        "newly_moved_sites",
        "newly_dated_levels",
        "unresolved_sites",
        "sites_with_any_chronology_refusal",
        "sites_without_chronology_refusal",
        "unresolved_levels",
        "levels_with_chronology_refusal",
        "levels_without_chronology_refusal",
        "interpretation",
    )
    peers = {
        "period-gains.csv": _csv(period_rows, period_fields),
        "whole-site-recovery.csv": _csv(site_rows, site_fields),
        "sample-evidence.csv": _csv(sample_rows, sample_fields),
        "source-label-observations.csv": _csv(label_rows, label_fields),
        "screen-partition.json": _json(records["screen_partition"]),
        "review.json": _json(records),
        "scenario-controls.json": _json(_scenario_controls()),
        "index.html": index_html(records, period_rows),
    }
    for site in sites:
        identity = site["site_id"].removeprefix("neotoma:site:")
        peers[f"sites/{identity}/age-depth.svg"] = age_depth_svg(site, samples)
    return peers


def _owner_snapshot(repository: Path) -> dict[str, str]:
    own = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/"
    paths = [
        *(
            own + "swedish_whole_site_recovery/" + name + ".py"
            for name in (
                "roster",
                "chronology",
                "chronology_source",
                "source",
                "source_limits",
                "records",
                "render",
                "publication",
                "reader",
                "periods",
            )
        ),
        *(
            own + name
            for name in (
                "pollen_reconstruction/national_execution/planning.py",
                "pollen_count_balance/source.py",
                "pollen_count_balance/access.py",
                "pollen_count_balance/licensed_native.py",
                "pollen_reconstruction/observed_profiles/profiles.py",
                "swedish_recent_ages/authorized_claims.py",
                "swedish_recent_ages/authorized_support.py",
                "swedish_source_use/neotoma_public.py",
                "swedish_source_use/neotoma_chronology.py",
                "swedish_source_use/neotoma_json.py",
                "swedish_source_use/purposes.py",
            )
        ),
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/catalog.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/published_inventory/reading.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/source_evidence.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/relational/chronology.py",
    ]
    if Path(__file__).resolve() != (repository / paths[7]).resolve():
        raise ValueError(
            "Recovery publisher is not loaded from the declared repository"
        )
    return {
        path: _digest(read_regular_file(repository / path, max_bytes=8 * 1024 * 1024))
        for path in paths
    }


def _publish_captured(
    repository: Path,
    output: Path,
    review: SourceReview,
    search_path: Path,
    search_sha256: str,
    expected_scope_sha256: str,
    owner_hashes: dict[str, str],
    command: list[str],
) -> None:
    """Render a caller-supplied capture; only the CLI performs fresh authority capture."""
    repository = repository.resolve(strict=True)
    raw = read_regular_file(search_path, max_bytes=16 * 1024 * 1024)
    if len(search_sha256) != 64 or _digest(raw) != search_sha256:
        raise ValueError("Source-search review differs from its declared identity")
    search = decode_neotoma_source(raw)
    entries = search.get("entries")
    if not isinstance(entries, list):
        raise ValueError("Source-search review has no site entries")
    records = decode_neotoma_source(
        _json(
            build_records(review, entries, expected_scope_sha256=expected_scope_sha256)
        )
    )
    peers = build_products(records)
    review.assert_unchanged()
    if (
        _owner_snapshot(repository) != owner_hashes
        or read_regular_file(search_path, max_bytes=16 * 1024 * 1024) != raw
    ):
        raise ValueError("Recovery source or search evidence changed during review")
    try:
        destination = require_absent_artifact_output(
            repository, output if output.is_absolute() else repository / output
        )
    except ReportRebuildError as error:
        raise ValueError(
            "A new ordinary directory under repository artifacts is required"
        ) from error
    parent = destination.parent.stat(follow_symlinks=False)
    metadata = {
        "schema_version": "swedish-whole-site-recovery.v1",
        "repository_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repository, text=True
        ).strip(),
        "revision_scope": "Repository HEAD and before/after named owner bytes; not a complete execution attestation.",
        "authority_scope": "Source-use records describe the supplied capture; independent fresh authorization requires the CLI capture path and trusted execution evidence.",
        "owner_sha256": owner_hashes,
        "source_inputs": review.source_evidence.input_records(),
        "register_sha256": review.register_sha256,
        "screen_sha256": review.screen_sha256,
        "search_review_sha256": search_sha256,
        "reviewed_scope_sha256": expected_scope_sha256,
        "reviewed_scope_qualification": "Caller-pinned interpretation; the digest does not authenticate review or prove that bounds follow from the note.",
        "command": command,
        "observed_source_use": review.counts["source_use"],
        "chronology_source_use": {
            key: {
                "status": value["status"],
                "reason": value.get("reason"),
                "authority": value.get("authority"),
            }
            for key, value in review.chronologies.items()
        },
        "screen_summary": records["screen_summary"],
        "period_design_sha256": period_design_digest(),
        "period_design_scope": "Maintained source-window labels and parsed bounds; not a chronology selection or source authentication.",
        "rights": "Private scoped source review only; external candidate contents and public redistribution are not authorized by this receipt.",
        "scientific_admission": "not established; no chronology selection supplied",
        "product_sha256": {name: _digest(value) for name, value in peers.items()},
    }
    manifest = _json(metadata)
    with OwnedTreeWriter(
        destination,
        max_bytes=sum(map(len, peers.values())) + len(manifest),
        max_files=len(peers) + 1,
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        for name, value in peers.items():
            writer.write_bytes(name, value)
        review.assert_unchanged()
        if (
            _owner_snapshot(repository) != owner_hashes
            or read_regular_file(search_path, max_bytes=16 * 1024 * 1024) != raw
        ):
            raise ValueError(
                "Recovery source or search evidence changed during publication"
            )
        writer.validate_publication_attachment(destination)
        writer.write_bytes("manifest.json", manifest)
        review.assert_unchanged()
        if (
            _owner_snapshot(repository) != owner_hashes
            or read_regular_file(search_path, max_bytes=16 * 1024 * 1024) != raw
        ):
            raise ValueError(
                "Recovery source or search evidence changed during publication"
            )
        writer.validate_publication_attachment(destination)


def publish(
    *,
    repository: Path,
    raw_root: Path,
    relational_root: Path,
    register: Path,
    register_sha256: str,
    screen: Path,
    authority: Path,
    capture_sha256: str,
    search_path: Path,
    search_sha256: str,
    expected_scope_sha256: str,
    output: Path,
    command: list[str],
) -> None:
    """Capture current source-use decisions before producing private artifacts.

    Consistent output is not an independent authentication of an unsigned bundle.
    """
    repository = repository.resolve(strict=True)
    owner_hashes = _owner_snapshot(repository)
    review = capture_source_review(
        raw_root,
        relational_root,
        register,
        register_sha256,
        screen,
        authority=authority,
        capture_sha256=capture_sha256,
    )
    _publish_captured(
        repository,
        output,
        review,
        search_path,
        search_sha256,
        expected_scope_sha256,
        owner_hashes,
        command,
    )


def main(argv: list[str] | None = None) -> int:
    """Capture fresh source decisions and write one new private review."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "raw-root",
        "relational-root",
        "screen",
        "register",
        "authority",
        "search-review",
        "output",
    ):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in ("register-sha256", "capture-sha256", "search-sha256", "scope-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args(argv)
    publish(
        repository=args.repository,
        raw_root=args.raw_root,
        relational_root=args.relational_root,
        register=args.register,
        register_sha256=args.register_sha256,
        screen=args.screen,
        authority=args.authority,
        capture_sha256=args.capture_sha256,
        search_path=args.search_review,
        search_sha256=args.search_sha256,
        expected_scope_sha256=args.scope_sha256,
        output=args.output,
        command=[
            "python",
            "-m",
            __spec__.name if __spec__ else __name__,
            *(sys.argv[1:] if argv is None else argv),
        ],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
