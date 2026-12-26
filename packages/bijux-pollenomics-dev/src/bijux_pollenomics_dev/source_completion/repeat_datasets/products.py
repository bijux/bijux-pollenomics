"""Render private repeat decisions without promoting source overlap to independence."""

from __future__ import annotations

import csv
from hashlib import sha256
from html import escape
import io
import json
import os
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
    """Show each reported-depth comparison, including unresolved and absent overlaps."""
    height = 140 + sum(78 + 19 * len(pair["horizons"]) for pair in pairs)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1300" height="{height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Reported-depth overlaps between retained source datasets</title>',
        '<desc id="desc">Literal source depth labels are not aligned physical horizons. Matching vectors do not prove duplication or independent cores. All raw sample IDs survive.</desc>',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" font-size="12" fill="#172b4d">',
        '<text x="20" y="25">Source overlap review: no independent pool is admitted</text>',
        '<text x="20" y="48">Depth units, offsets and physical identities require their own evidence.</text>',
    ]
    y = 78
    for pair in pairs:
        label = f"{pair['site_id']}: {pair['first_dataset_id']} / {pair['second_dataset_id']}"
        lines.append(f'<text x="20" y="{y}">{escape(label)}</text>')
        lines.append(
            f'<text x="20" y="{y + 20}">{escape(str(pair["decision"]))}; '
            f"{escape(str(pair['depth_unit_comparison']))}</text>"
        )
        y += 40
        for horizon in pair["horizons"]:
            matched = horizon["literal_pollen_vectors_equal"]
            status = (
                "equal literal vectors"
                if matched is True
                else (
                    "different literal vectors"
                    if matched is False
                    else "unresolved comparison"
                )
            )
            label = (
                f"{horizon['reported_depth']}: "
                f"{', '.join(horizon['first_sample_ids'])} / "
                f"{', '.join(horizon['second_sample_ids'])}; {status}"
            )
            lines.append(f'<text x="35" y="{y}">{escape(label)}</text>')
            y += 19
        if not pair["horizons"]:
            lines.append(f'<text x="35" y="{y}">No shared reported depth labels</text>')
        y += 38
    lines.append("</g></svg>")
    return ("\n".join(lines) + "\n").encode()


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
        "product_sha256": {
            name: sha256(raw).hexdigest() for name, raw in peers.items()
        },
    }
    peers["manifest.json"] = (
        json.dumps(metadata, sort_keys=True, indent=2) + "\n"
    ).encode()
    with OwnedTreeWriter(
        destination, max_bytes=32_000_000, max_files=len(peers)
    ) as writer:
        os.chmod(destination, 0o700, follow_symlinks=False)
        for name, raw in peers.items():
            writer.write_bytes(name, raw)
            os.chmod(destination / name, 0o600, follow_symlinks=False)
        writer.validate_attachment()
