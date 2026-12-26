"""Publish private, reproducible context inventories and qualified cross-tabs."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
from html import escape
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

from bijux_pollenomics.core.filesystem import OwnedTreeWriter
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)

from .sources import collect


def context_matrix(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Count source context claims, keeping partitions and periods separate."""
    fields = (
        "source_partition",
        "source_period",
        "context_class",
        "review_route",
        "model_footprint_status",
    )
    counts = Counter(tuple(row[field] for field in fields) for row in rows)
    return [
        dict(zip(fields, key, strict=True), context_claims=count)
        for key, count in sorted(
            counts.items(), key=lambda item: tuple(str(x) for x in item[0])
        )
    ]


def csv_bytes(rows: list[dict[str, Any]]) -> bytes:
    """Keep null distinct from an empty literal while refusing spreadsheet formulas."""
    if not rows or any(set(row) != set(rows[0]) for row in rows):
        raise ValueError("Context output rows must share a nonempty schema")
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        encoded = {
            key: json.dumps(value, ensure_ascii=False)
            if key in {"literal_context", "source_period"}
            else value
            for key, value in row.items()
        }
        if any(
            isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@"))
            for value in encoded.values()
        ):
            raise ValueError("Context text is unsafe for spreadsheet CSV")
        writer.writerow(encoded)
    return output.getvalue().encode("utf-8")


def matrix_svg(rows: list[dict[str, Any]]) -> bytes:
    """Show literal context support without combining independent source denominators."""
    classes = (
        "lake",
        "bog",
        "mixed",
        "drained_lake",
        "mire",
        "fen",
        "marsh",
        "unknown",
    )
    groups = list(
        dict.fromkeys((row["source_partition"], row["source_period"]) for row in rows)
    )
    counts = Counter(
        (row["source_partition"], row["source_period"], row["context_class"])
        for row in rows
    )
    height = 220 + 30 * len(groups)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="{height}" viewBox="0 0 1400 {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Source depositional context and model review routes</title>',
        '<desc id="desc">Counts refer to source context claims within separate partitions and source periods. They are not independent basins, pollen observations or admitted models.</desc>',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" font-size="12" fill="#172b4d">',
        '<text x="20" y="28">Depositional context inventory</text>',
        '<text x="20" y="52">Separate source partitions and periods; all model footprints remain unqualified.</text>',
        '<text x="20" y="76">L/B windows are publication claims; a current lake label is not a timeless receptor model.</text>',
    ]
    labels = {
        "neotoma": "Neotoma collection units",
        "landclim:897303:landclim_i_land_cover_types.xlsx": "LandClim I · LCT source rows",
        "landclim:897303:landclim_i_plant_functional_types.xlsx": "LandClim I · PFT source rows",
        "landclim:900966:marquer_2017_reveals_taxa_grid_cells.xlsx": "Marquer · publication rows",
        "landclim:937075:landclim_ii_site_metadata.xlsx": "LandClim II · publication rows",
    }
    for column, category in enumerate(classes):
        lines.append(
            f'<text text-anchor="middle" x="{585 + 95 * column}" y="110">{escape(category.replace("_", " "))}</text>'
        )
    for index, (partition, period) in enumerate(groups):
        y = 125 + 30 * index
        label = f"{labels.get(partition, partition)} · {period or 'no dated context'}"
        lines.append(f'<text x="20" y="{y + 18}">{escape(label)}</text>')
        for column, category in enumerate(classes):
            count = counts[(partition, period, category)]
            x = 540 + 95 * column
            fill = "#e3eef7" if count else "#fafafa"
            lines.extend(
                [
                    f'<rect x="{x}" y="{y}" width="90" height="25" fill="{fill}" stroke="#dae1e7"/>',
                    f'<text text-anchor="middle" x="{x + 45}" y="{y + 18}">{count}</text>',
                ]
            )
    footer = 150 + 30 * len(groups)
    lines.extend(
        [
            f'<text x="20" y="{footer}">Lake → lake-model review; bog → bog-model review; mixed/drained → dated regimes; mire/fen/marsh → wetland review; unknown → source review.</text>',
            f'<text x="20" y="{footer + 22}">Counts are context claims, not independent sites. LCT/PFT may repeat sequences; windows do not establish qualified historical transitions.</text>',
        ]
    )
    return ("\n".join([*lines, "</g></svg>"]) + "\n").encode()


def review_html(rows: list[dict[str, Any]]) -> bytes:
    """Present every retained context and the evidence still needed for modeling."""
    fields = (
        "source_partition",
        "source_record_id",
        "literal_context",
        "source_period",
        "context_class",
        "review_route",
        "dated_regime_status",
        "model_footprint_status",
    )
    content = [
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Depositional context inventory</title>',
        "<h1>Depositional context inventory</h1><p>Private source review. Source records, edition representations and window cells are distinct from independent basins and observed pollen samples. No model is admitted by these roles. Publication rights remain unresolved.</p>",
        "<p>LandClim I window symbols retain their original period labels. Other labels have no qualified historical regime. Mixed, drained, fen, marsh and mire contexts require their own evidence; nearest-lake geometry supplies neither historical context nor a lake radius. A source window does not independently validate a dated transition.</p>",
        "<table><thead><tr>"
        + "".join(f"<th>{escape(field)}</th>" for field in fields)
        + "</tr></thead><tbody>",
    ]
    for row in rows:
        content.append(
            "<tr>"
            + "".join(
                f"<td>{escape(str(row[field])) if row[field] is not None else 'unavailable'}</td>"
                for field in fields
            )
            + "</tr>"
        )
    return ("\n".join([*content, "</tbody></table></html>"]) + "\n").encode()


def publish(
    repository: Path, output: Path, product: dict[str, Any], command: list[str]
) -> None:
    """Write a new private artifact bundle; preserve any failed publication evidence."""
    repository = repository.resolve(strict=True)
    destination = require_absent_artifact_output(
        repository, output if output.is_absolute() else repository / output
    )
    rows = product["roles"]
    peers = {
        "basin-roles.csv": csv_bytes(rows),
        "context-matrix.csv": csv_bytes(context_matrix(rows)),
        "context-matrix.svg": matrix_svg(rows),
        "context-review.html": review_html(rows),
    }
    metadata = {key: value for key, value in product.items() if key != "roles"}
    metadata.update(
        schema_version="swedish-depositional-context.v1",
        command=command,
        source_revision=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repository, text=True
        ).strip(),
        units="source context claims; partition and period denominators must not be combined as physical basins",
        role_rows=len(rows),
        source_records=len(
            {(r["source_partition"], r["source_context_owner_id"]) for r in rows}
        ),
        product_sha256={
            name: hashlib.sha256(raw).hexdigest() for name, raw in peers.items()
        },
    )
    peers["manifest.json"] = (
        json.dumps(metadata, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode()
    with OwnedTreeWriter(
        destination, max_bytes=32_000_000, max_files=len(peers)
    ) as writer:
        os.chmod(destination, 0o700, follow_symlinks=False)
        for name, raw in peers.items():
            writer.write_bytes(name, raw)
            os.chmod(destination / name, 0o600, follow_symlinks=False)
        writer.validate_attachment()


def main(argv: list[str] | None = None) -> int:
    """Generate the private source-qualified Swedish depositional-context inventory."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repository", "register", "publication-bridge", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("register-sha256", "bridge-manifest-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args(argv)
    product = collect(
        repository=args.repository,
        register=args.register,
        register_sha256=args.register_sha256,
        publication_bridge=args.publication_bridge,
        bridge_manifest_sha256=args.bridge_manifest_sha256,
    )
    publish(
        args.repository,
        args.output,
        product,
        [
            "python",
            "-m",
            __spec__.name if __spec__ else __name__,
            *(sys.argv[1:] if argv is None else argv),
        ],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
