"""Render private repeat decisions without promoting source overlap to independence."""

from __future__ import annotations

import csv
from hashlib import sha256
from html import escape
import io
import json
import math
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.core.filesystem import OwnedTreeWriter
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)


def decision_csv(pairs: list[dict[str, Any]]) -> bytes:
    """Encode nested source evidence explicitly and preserve nulls and signed numbers."""
    if not pairs or any(set(pair) != set(pairs[0]) for pair in pairs):
        raise ValueError("Repeat decisions require a nonempty common schema")
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(pairs[0]), lineterminator="\n")
    writer.writeheader()
    for pair in pairs:
        encoded = {}
        for key, value in pair.items():
            if isinstance(value, str) and value.lstrip().startswith(
                ("=", "+", "-", "@")
            ):
                raise ValueError("Repeat decision text is unsafe for spreadsheet CSV")
            encoded[key] = json.dumps(value, ensure_ascii=False, allow_nan=False)
        writer.writerow(encoded)
    return output.getvalue().encode()


def depth_overlap_svg(pairs: list[dict[str, Any]]) -> bytes:
    """Plot separate reported-depth strips; connectors show literal labels only."""
    height = 100 + 470 * len(pairs)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1300" height="{height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Reported-depth overlaps between retained source datasets</title>',
        '<desc id="desc">Literal source depth labels are not aligned physical horizons. Each strip has its own scale. Dotted connectors identify equal reported labels only. Matching vectors do not prove duplication or independent cores. Hover over a mark to inspect every source sample ID.</desc>',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" font-size="12" fill="#172b4d">',
        '<text x="20" y="25">Source overlap review: no independent pool is admitted</text>',
        '<text x="20" y="48">Separate depth scales; source units and offsets remain explicit. Green = equal vectors, red = different, grey = unresolved or unpaired.</text>',
    ]
    for index, pair in enumerate(pairs):
        top = 90 + 470 * index
        label = f"{pair['site_id']}: {pair['first_dataset_id']} / {pair['second_dataset_id']}"
        depth_unit = pair.get("documented_depth_unit")
        unit_label = (
            f"{depth_unit} (documented Neotoma profile)"
            if depth_unit
            else "unqualified native unit"
        )
        lines.extend(
            [
                f'<text x="20" y="{top}">{escape(label)}</text>',
                f'<text x="20" y="{top + 22}">{escape(str(pair["decision"]))}; {escape(str(pair["depth_unit_comparison"]))}; depths: {escape(unit_label)}</text>',
            ]
        )
        statuses = {row["reported_depth"]: row for row in pair["horizons"]}
        positions: dict[str, dict[int | float, float]] = {}
        for x, dataset in (
            (240, pair["first_dataset_id"]),
            (850, pair["second_dataset_id"]),
        ):
            profile = pair["source_profiles"][dataset]
            positions[dataset] = {}
            lines.append(f'<text x="{x - 80}" y="{top + 50}">{escape(dataset)}</text>')
            if not profile:
                lines.append(
                    f'<text x="{x - 80}" y="{top + 80}">No finite reported depths</text>'
                )
                continue
            lower = min(row["reported_depth"] for row in profile)
            upper = max(row["reported_depth"] for row in profile)
            if not math.isfinite(upper - lower):
                raise ValueError("Reported depth range cannot be plotted finitely")
            lines.append(
                f'<line x1="{x}" x2="{x}" y1="{top + 70}" y2="{top + 370}" stroke="#8291a3"/>'
            )
            for row in profile:
                depth = row["reported_depth"]
                fraction = (depth - lower) / (upper - lower) if upper != lower else 0.5
                y = top + 70 + 300 * fraction
                positions[dataset][depth] = y
                comparison = statuses.get(depth)
                match = (
                    comparison["literal_pollen_vectors_equal"] if comparison else None
                )
                color = (
                    "#20734c"
                    if match is True
                    else "#b7463e"
                    if match is False
                    else "#8291a3"
                )
                status = (
                    "equal literal vectors"
                    if match is True
                    else "different literal vectors"
                    if match is False
                    else "unresolved comparison"
                )
                title = f"{dataset}; source depth {depth}; {', '.join(row['sample_ids'])}; {status}"
                lines.append(
                    f'<circle cx="{x}" cy="{y:.3f}" r="4" fill="{color}"><title>{escape(title)}</title></circle>'
                )
            for depth, y in ((lower, top + 70), (upper, top + 370)):
                lines.append(
                    f'<text x="{x - 65}" y="{y + 4}">{escape(str(depth))}</text>'
                )
            lines.append(
                f'<text x="{x - 80}" y="{top + 395}">{len(profile)} depth labels; {sum(len(row["sample_ids"]) for row in profile)} sample IDs</text>'
            )
        first, second = (
            positions[pair[name]] for name in ("first_dataset_id", "second_dataset_id")
        )
        for depth in first.keys() & second.keys():
            lines.append(
                f'<line x1="247" x2="843" y1="{first[depth]:.3f}" y2="{second[depth]:.3f}" stroke="#bac6d0" stroke-dasharray="3 5"><title>Equal reported label {escape(str(depth))}; physical alignment unestablished</title></line>'
            )
        if not pair["horizons"]:
            lines.append(
                f'<text x="20" y="{top + 425}">No shared reported depth labels</text>'
            )
    return ("\n".join([*lines, "</g></svg>"]) + "\n").encode()


def publish(
    repository: Path, output: Path, product: dict[str, Any], command: list[str]
) -> None:
    """Write an absent private artifact bundle from already authorized source results.

    The producer owns source-use authorization before comparison. Filesystem
    permissions protect local output; they are not an analytical licence grant.
    """
    repository = repository.resolve(strict=True)
    destination = require_absent_artifact_output(
        repository, output if output.is_absolute() else repository / output
    )
    parent = destination.parent.stat(follow_symlinks=False)
    parent_identity = parent.st_dev, parent.st_ino
    pairs = product["pairs"]
    peers = {
        "repeat-dataset-decisions.csv": decision_csv(pairs),
        "depth-overlap.svg": depth_overlap_svg(pairs),
        "source-comparison.json": (
            json.dumps(
                product, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2
            )
            + "\n"
        ).encode(),
    }
    metadata = {
        "schema_version": "swedish-repeat-dataset-decisions.v1",
        "source_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repository, text=True
        ).strip(),
        "command": command,
        "units": "source dataset pairs and reported-depth labels; not independent cores",
        "pair_rows": len(pairs),
        "source_sites": len({pair["site_id"] for pair in pairs}),
        "selected_datasets": product["selected_datasets"],
        "selected_samples": product["selected_samples"],
        "register_sha256": product["register_sha256"],
        "scientific_admission": product["scientific_admission"],
        "source_depth_profile": product.get("source_depth_profile"),
        "product_sha256": {
            name: sha256(raw).hexdigest() for name, raw in peers.items()
        },
    }
    peers["manifest.json"] = (
        json.dumps(metadata, sort_keys=True, indent=2) + "\n"
    ).encode()
    with OwnedTreeWriter(
        destination,
        max_bytes=32_000_000,
        max_files=len(peers),
        private=True,
        expected_parent=parent_identity,
    ) as writer:
        for name, raw in peers.items():
            writer.write_bytes(name, raw)
        writer.validate_publication_attachment(destination)
