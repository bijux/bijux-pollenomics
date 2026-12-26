"""Produce private source-qualified Swedish chronology recovery review sheets."""

from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
import hashlib
from html import escape
import io
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

from bijux_pollenomics.core.filesystem import OwnedTreeWriter, read_regular_file

from ...ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...ci.report_rebuild.contracts import ReportRebuildError
from .blockers import recorded_dependencies
from .register import RegisterBinding, bind_register
from .source import CapturedRecoveryReview, capture_source_review


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _csv(rows: list[dict[str, Any]], fields: tuple[str, ...]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        encoded: dict[str, Any] = {}
        for field in fields:
            value = row.get(field)
            if isinstance(value, (list, dict, tuple)):
                value = json.dumps(
                    value, ensure_ascii=False, sort_keys=True, allow_nan=False
                )
            if isinstance(value, str) and value.lstrip().startswith(
                ("=", "+", "-", "@")
            ):
                raise ValueError("Source text is unsafe for spreadsheet CSV")
            encoded[field] = value
        writer.writerow(encoded)
    return output.getvalue().encode("utf-8")


def _jsonl(rows: tuple[dict[str, Any], ...]) -> bytes:
    return b"".join(
        (
            json.dumps(row, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"
        ).encode("utf-8")
        for row in rows
    )


def _waterfall(captured: CapturedRecoveryReview) -> bytes:
    summary = captured.review.summary
    site_lookup = {row["site_id"]: row for row in captured.review.sites}
    before = summary["samples_before_screen"]
    after = summary["samples_screen_candidates"]
    complete_loss = sum(
        row["screen_refused"]
        for row in captured.review.sites
        if row["site_loss"] == "complete"
    )
    partial_loss = sum(
        row["screen_refused"]
        for row in captured.review.sites
        if row["site_loss"] == "partial"
    )
    if (
        any(
            type(value) is not int or value < 0
            for value in (before, after, complete_loss, partial_loss)
        )
        or before != after + complete_loss + partial_loss
        or summary["samples_screen_refused"] != complete_loss + partial_loss
    ):
        raise ValueError("Waterfall source sample counts do not reconcile")
    partial = next(
        (
            row
            for row in captured.review.samples
            if site_lookup[row["site_id"]]["site_loss"] == "partial"
        ),
        None,
    )
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="680" role="img" aria-labelledby="title desc">',
        '<title id="title">Swedish sample screen and site loss</title>',
        '<desc id="desc">Assigned Swedish source samples before and after a necessary count and age screen. Neither screen candidates nor source observations are LRA admissions.</desc>',
        '<rect width="100%" height="100%" fill="white"/><g font-family="sans-serif" fill="#172b4d" font-size="16">',
        f'<text x="20" y="35">Assigned source samples before screen: {summary["samples_before_screen"]}; sites: {summary["sites_before_screen"]}</text>',
        f'<text x="20" y="68">Necessary candidates: {summary["samples_screen_candidates"]}; refused: {summary["samples_screen_refused"]}; candidate sites: {summary["sites_before_screen"] - summary["site_loss_counts"].get("complete", 0)}</text>',
        f'<text x="20" y="101">Sites completely lost: {summary["site_loss_counts"].get("complete", 0)}; partial: {summary["site_loss_counts"].get("partial", 0)}; no loss: {summary["site_loss_counts"].get("none", 0)}</text>',
        '<text x="20" y="134">A missing age is not BP zero. Counts and depth are source leads, not an admitted LRA.</text>',
    ]
    if partial is not None:
        site = site_lookup[partial["site_id"]]
        name = captured.site_names.get(partial["site_id"]) or "unnamed source site"
        example = (
            f"Worked partial-loss case: {name} ({partial['site_id']}); "
            f"{site['screen_refused']} refused of {site['screen_total']} source samples."
        )
        detail = (
            f"Sample {partial['sample_id']}: source depth {partial['source_depth']} "
            f"(unit not asserted); route {partial['age_route']}."
        )
        lines.append(f'<text x="20" y="181">{escape(example)}</text>')
        lines.append(f'<text x="20" y="210">{escape(detail)}</text>')
    else:
        lines.append(
            '<text x="20" y="181">No partial-loss case is present in this input frame.</text>'
        )
    baseline, scale = 590, 220 / max(before, 1)
    bars = (
        ("before", "Assigned source", before, before, "#6a7c8f"),
        (
            "complete-site-loss",
            "Completely lost sites",
            complete_loss,
            before,
            "#b64d49",
        ),
        (
            "partial-site-loss",
            "Partially lost sites",
            partial_loss,
            before - complete_loss,
            "#c18a39",
        ),
        ("after", "Necessary candidates", after, after, "#287c92"),
    )
    lines.append(
        f'<line x1="50" y1="{baseline}" x2="1060" y2="{baseline}" stroke="#738190"/>'
    )
    for index, (role, label, count, upper, color) in enumerate(bars):
        x = 70 + 270 * index
        top = baseline - upper * scale
        height = count * scale
        lines.append(
            f'<rect data-role="{role}" data-source-samples="{count}" x="{x}" y="{top:.3f}" width="130" height="{height:.3f}" fill="{color}"/>'
        )
        sign = "−" if role in {"complete-site-loss", "partial-site-loss"} else ""
        lines.append(f'<text x="{x}" y="{top - 12:.3f}">{sign}{count:,}</text>')
        lines.append(
            f'<text x="{x - 15}" y="620" font-size="14">{escape(label)}</text>'
        )
        if index < 3:
            remaining = upper if index == 0 else upper - count
            y = baseline - remaining * scale
            lines.append(
                f'<line x1="{x + 130}" y1="{y:.3f}" x2="{x + 270}" y2="{y:.3f}" stroke="#a2adb7" stroke-dasharray="4 4"/>'
            )
    lines.append(
        '<text x="20" y="657" font-size="14">Source-screen sample membership; no independent-basin count, recovered cohort or LRA admission is inferred.</text>'
    )
    lines.append(
        f'<text x="20" y="245">Age-only source comparability: {summary["samples_with_comparable_source_age"]} samples across {summary["sites_with_comparable_source_age"]} sites have a comparable age.</text>'
    )
    lines.append(
        f'<text x="20" y="270">{summary["samples_without_comparable_source_age"]} samples and {summary["sites_without_comparable_source_age"]} sites lack a comparable age.</text>'
    )
    lines.append(
        '<text x="20" y="295">Comparable source ages are not selected chronologies or scientific admissions.</text>'
    )
    lines.extend(["</g></svg>", ""])
    return "\n".join(lines).encode("utf-8")


def _priority_html(
    blockers: tuple[dict[str, Any], ...],
    captured: CapturedRecoveryReview,
    binding: RegisterBinding,
) -> bytes:
    rows = [
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Swedish evidence recovery review</title>',
        "<h1>Swedish evidence recovery review</h1>",
        "<p>Private source-review artifact. Affected source sites are not independent basins, recovered samples or LRA admissions. Private source-use authorities are retained separately and do not authorize public export. Physical identities, costs, recent paired-window gains and regional effects remain unestablished; no budget ranking is asserted.</p>",
        "<p>No separately qualified depth table or depth-to-age mapping is established here; the age categories describe screen evidence and do not select a recovery decision.</p>",
        '<p>Missing ages are not BP zero. Retained count observations are in <a href="depth-count-observations.jsonl">the private source observation file</a>; a count candidate is not an admitted pollen denominator.</p>',
        '<p>Available and unavailable age cases, exact sample keys and claim references are in <a href="age-recovery.csv">the recovery list</a>. Native chronology rows and unresolved controls are in <a href="site-chronology.csv">the site review</a>; linked model, control, orphan and conflict rows are retained in <a href="chronology-evidence.jsonl">the source evidence file</a>.</p>',
        f"<p>The broader register retains {binding.total_registered_samples} samples: {binding.assigned_swedish_samples} assigned Swedish samples and {binding.other_registered_samples} other registered samples. Only the assigned Swedish frame is screened here.</p>",
        f"<p>Age-only source comparability: {captured.review.summary['samples_with_comparable_source_age']} samples across {captured.review.summary['sites_with_comparable_source_age']} sites have a comparable source age; {captured.review.summary['samples_without_comparable_source_age']} samples and {captured.review.summary['sites_without_comparable_source_age']} sites lack one. This does not select a chronology or admit an LRA input.</p>",
        "<h2>Retained screen support</h2><pre>"
        + escape(json.dumps(captured.review.summary, indent=2, sort_keys=True))
        + "</pre>",
        "<h2>Evidence dependencies</h2><p>One shared source item appears once. Samples with another unresolved or unassessed requirement cannot be reported as recovered by resolving this item alone.</p>",
        "<p>Screen priority orders conditional upper bounds on additional screened source sites, then sample records. Equal bounds use stable source IDs for display. These are not feasible or achieved gains: evidence may remain unavailable and future scientific-admission requirements remain separate. Unknown dimensions are not scored as zero. Owner links identify evidence responsibility, not an assertion that the linked issue is open.</p>",
        "<table><thead><tr><th>Order</th><th>Evidence item</th><th>Role</th><th>Status</th><th>Additional source sites: upper bound</th><th>Sample records: upper bound</th><th>Affected source sites</th><th>Affected samples</th><th>Other requirements open</th><th>Scientific owner</th></tr></thead><tbody>",
    ]
    samples_by_id = {row["sample_id"]: row for row in captured.review.samples}
    supported = next(
        (
            record
            for record in captured.count_observations
            if record.get("count_status") == "count_candidate"
        ),
        None,
    )
    unavailable = next(
        (
            row
            for row in captured.review.samples
            if row["age_route"] == "no_typed_or_numeric_age"
        ),
        None,
    )
    examples = ["<h2>Source record examples</h2>"]
    if supported is not None:
        observation = supported["source_observation"]
        sample = samples_by_id[observation["sample_id"]]
        site_name = captured.site_names.get(sample["site_id"]) or "unnamed source site"
        text = (
            f"Supported source-count lead: {site_name}, {sample['sample_id']}; "
            f"value {observation.get('source_value')} {observation.get('source_unit')}. "
            "This is a screen candidate, not an admitted pollen denominator or LRA."
        )
        examples.append("<p>" + escape(text) + "</p>")
    else:
        examples.append(
            "<p>No source-count candidate was retained in this input frame.</p>"
        )
    if unavailable is not None:
        site_name = (
            captured.site_names.get(unavailable["site_id"]) or "unnamed source site"
        )
        text = (
            f"Unavailable age: {site_name}, {unavailable['sample_id']}; "
            "the source has no typed or numerical sample age. Missing is not zero."
        )
        examples.append("<p>" + escape(text) + "</p>")
    else:
        examples.append("<p>No null-age case was retained in this input frame.</p>")
    rows[3:3] = examples
    ordered = sorted(
        blockers,
        key=lambda row: (
            row["screen_priority_rank"] is None,
            row["screen_priority_rank"] or 0,
            row["dependency_id"],
        ),
    )
    for row in ordered:
        owner = str(row["scientific_owner"])
        rows.append(
            "<tr>"
            + "".join(
                "<td>"
                + ("unavailable" if row[key] is None else escape(str(row[key])))
                + "</td>"
                for key in (
                    "screen_priority_rank",
                    "dependency_id",
                    "role",
                    "status",
                    "conditional_new_screen_sites_upper_bound",
                    "conditional_screen_samples_upper_bound",
                    "affected_source_sites",
                    "affected_samples",
                    "samples_with_other_unresolved_requirements",
                )
            )
            + '<td><a href="'
            + escape(owner, quote=True)
            + '">Issue</a></td></tr>'
        )
    rows.append("</tbody></table></html>")
    return ("\n".join(rows) + "\n").encode("utf-8")


def build_products(
    captured: CapturedRecoveryReview, binding: RegisterBinding
) -> dict[str, bytes]:
    """Render private source records and qualified source-screen priority bounds."""
    sites = {row["site_id"]: row for row in captured.review.sites}
    samples = [
        {
            **row,
            "site_name": captured.site_names.get(row["site_id"]),
            "site_name_status": "reported"
            if captured.site_names.get(row["site_id"])
            else "missing",
            "site_loss": sites[row["site_id"]]["site_loss"],
        }
        for row in captured.review.samples
    ]
    unit_rows = [
        {
            **row,
            "site_name": captured.site_names.get(row["site_id"]),
            **{
                key: sites[row["site_id"]][key]
                for key in (
                    "screen_total",
                    "screen_candidates",
                    "screen_refused",
                    "site_loss",
                    "multiple_comparable_claim_samples",
                )
            },
        }
        for row in captured.unit_evidence
    ]
    authorized: set[str] = set()
    if captured.source_use is not None:
        counts = captured.source_use["count_balance"]
        authorized = (
            set(counts["permitted"])
            & set(counts["metadata_authorities"])
            & {
                f"neotoma:dataset:{identity}"
                for identity in captured.source_use["chronology_review"]
            }
        )
    blockers = recorded_dependencies(
        captured.review.samples,
        site_losses={key: row["site_loss"] for key, row in sites.items()},
        privately_authorized_datasets=authorized,
    )
    return {
        "age-recovery.csv": _csv(
            samples,
            (
                "sample_id",
                "site_id",
                "site_name",
                "site_name_status",
                "collection_unit_id",
                "dataset_id",
                "source_depth",
                "depth_unit",
                "site_loss",
                "age_route",
                "native_age_field_status",
                "native_age_occurrences",
                "normalized_age_occurrences",
                "typed_or_numeric_age_occurrences",
                "null_valued_age_occurrences",
                "native_age_correspondence",
                "age_claim_ids",
                "age_refusal_reasons",
                "screen_refusal_reasons",
                "count_candidate_observations",
            ),
        ),
        "sample-waterfall.svg": _waterfall(captured),
        "site-chronology.csv": _csv(
            unit_rows,
            (
                "site_id",
                "site_name",
                "collection_unit_id",
                "screen_total",
                "screen_candidates",
                "screen_refused",
                "site_loss",
                "multiple_comparable_claim_samples",
                "sample_count",
                "sample_depth_present",
                "native_age_omitted_samples",
                "native_age_null_samples",
                "native_age_empty_array_samples",
                "native_age_records_present_samples",
                "native_age_occurrences",
                "normalized_age_occurrences",
                "typed_or_numeric_age_occurrences",
                "null_valued_age_occurrences",
                "native_age_correspondence",
                "chronology_rows",
                "identified_chronology_rows",
                "control_rows",
                "controls_with_age_and_depth_fields",
                "control_conflicts",
                "orphan_chronology_rows",
                "orphan_control_rows",
                "orphan_reason_counts",
                "depth_age_mapping_status",
            ),
        ),
        "age-claims.jsonl": _jsonl(captured.age_claims),
        "chronology-evidence.jsonl": _jsonl(captured.chronology_evidence),
        "depth-count-observations.jsonl": _jsonl(captured.count_observations),
        "blockers.csv": _csv(
            list(blockers),
            (
                "dependency_id",
                "mechanism",
                "status",
                "scientific_owner",
                "role",
                "conditional_screen_samples_upper_bound",
                "conditional_new_screen_sites_upper_bound",
                "screen_priority_rank",
                "affected_source_sites",
                "affected_samples",
                "samples_with_other_unresolved_requirements",
                "independent_basins",
                "recent_paired_windows",
                "regions",
                "acquisition_cost",
                "coverage_gain",
                "ranking_status",
                "recovered_samples",
            ),
        ),
        "evidence-priorities.html": _priority_html(blockers, captured, binding),
    }


def publish(
    repository: Path,
    output: Path,
    captured: CapturedRecoveryReview,
    binding: RegisterBinding,
    screen_path: Path,
    register_path: Path,
    command: list[str],
) -> None:
    """Write a new private bundle; a missing manifest identifies incomplete output."""
    repository = repository.resolve(strict=True)
    try:
        destination = require_absent_artifact_output(
            repository, output if output.is_absolute() else repository / output
        )
    except ReportRebuildError as error:
        raise ValueError(
            "A new ordinary directory under repository artifacts is required"
        ) from error
    parent = destination.parent.stat(follow_symlinks=False)
    parent_identity = parent.st_dev, parent.st_ino
    peers = build_products(captured, binding)
    captured.source_evidence.assert_unchanged()
    if (
        _digest(read_regular_file(screen_path, max_bytes=128 * 1024 * 1024))
        != captured.screen_sha256
    ):
        raise ValueError("Screen changed before publication")
    if (
        _digest(read_regular_file(register_path, max_bytes=128 * 1024 * 1024))
        != binding.register_sha256
    ):
        raise ValueError("Register changed before publication")
    metadata = {
        "schema_version": "swedish-chronology-recovery-review.v1",
        "repository_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repository, text=True
        ).strip(),
        "repository_revision_scope": "repository HEAD; executing code and clean checkout are not independently authenticated",
        "command": command,
        "source_snapshot_id": captured.source_snapshot_id,
        "raw_manifest_sha256": captured.raw_manifest_sha256,
        "normalized_manifest_sha256": captured.normalized_manifest_sha256,
        "screen_sha256": captured.screen_sha256,
        "register": asdict(binding),
        "owner_evidence_status": captured.owner_evidence_status,
        "unresolved_inventory_occurrences": captured.unresolved_inventory_occurrences,
        "input_records": captured.source_evidence.input_records(),
        "summary": captured.review.summary,
        "units": {
            "ages": "source claim units; missing values remain null",
            "depth": "source depth, unit not asserted",
            "counts": "source observations, candidate status is not pollen denominator admission",
            "sites": "assigned source identities, not independent basins",
        },
        "source_use": captured.source_use,
        "rights": "scoped private count-balance and chronology review; retain source licence conditions"
        if captured.source_use is not None
        else "source-use authority not supplied; private formatting alone is not permission",
        "scientific_admission": "not established",
        "product_sha256": {name: _digest(raw) for name, raw in peers.items()},
    }
    peers["manifest.json"] = (
        json.dumps(metadata, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    with OwnedTreeWriter(
        destination,
        max_bytes=sum(map(len, peers.values())),
        max_files=len(peers),
        private=True,
        expected_parent=parent_identity,
    ) as writer:
        for name, raw in peers.items():
            writer.write_bytes(name, raw)
        writer.validate_publication_attachment(destination)


def main(argv: list[str] | None = None) -> int:
    """Replay source evidence and publish one private recovery review."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "raw-root",
        "relational-root",
        "screen",
        "register",
        "authority",
        "output",
    ):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--screen-sha256", required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--capture-sha256", required=True)
    args = parser.parse_args(argv)
    captured = capture_source_review(
        args.raw_root,
        args.relational_root,
        args.screen,
        args.screen_sha256,
        authority=args.authority,
        capture_sha256=args.capture_sha256,
    )
    binding = bind_register(captured, args.register, args.register_sha256)
    command = [
        "python",
        "-m",
        __spec__.name if __spec__ else __name__,
        *(sys.argv[1:] if argv is None else argv),
    ]
    publish(
        args.repository,
        args.output,
        captured,
        binding,
        args.screen,
        args.register,
        command,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
