"""Publish complete private bridge products without granting source rights."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
from html import escape
import io
import json
from pathlib import Path
import re
import subprocess
from typing import Any

from ..swedish_register.artifacts import new_artifact
from .inputs import collect, digest


def csv_bytes(rows: list[dict[str, Any]]) -> bytes:
    """Serialize nullable claims and structured graph fields without flattening links."""
    output = io.StringIO(newline="")
    fields = list(dict.fromkeys(key for row in rows for key in row))
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        encoded = {}
        for key, value in row.items():
            if isinstance(value, (dict, list, tuple, bool)):
                value = json.dumps(
                    value, ensure_ascii=False, sort_keys=True, allow_nan=False
                )
            if isinstance(value, str) and value.lstrip().startswith(("=", "+", "@")):
                raise ValueError("Publication text is unsafe for a spreadsheet CSV")
            if (
                isinstance(value, str)
                and value.lstrip().startswith("-")
                and value.strip() != "-"
                and re.fullmatch(r"-\d{1,3}\.\d{2}\.\d{2}(?:\.\d+)?[NSEW]", value)
                is None
            ):
                try:
                    numeric = Decimal(value)
                except InvalidOperation:
                    raise ValueError(
                        f"Publication text in {key} is unsafe for a spreadsheet CSV"
                    ) from None
                if not numeric.is_finite():
                    raise ValueError("Publication text is unsafe for a spreadsheet CSV")
            encoded[key] = value
        writer.writerow(encoded)
    return output.getvalue().encode("utf-8")


def boundary_svg(bridge: list[dict[str, Any]]) -> bytes:
    """Show both country-membership differences as reported sample claims."""
    rows = [r for r in bridge if r["geography_relation"] != "not_assessed"]
    height = 180 + 32 * len(rows)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="{height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Swedish sequence and selected-centre membership</title>',
        '<desc id="desc">Publication metadata membership and reported sample claims; individual released-estimate contributions and independence remain unresolved.</desc>',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" font-size="14" fill="#172b4d">',
        '<text x="20" y="30">LandClim II: both geographic anti-joins</text>',
        '<text x="20" y="55">Reported sample claims are not recovered observations or verified window contributions.</text>',
    ]
    for index, row in enumerate(rows):
        text = (
            f"{row['source_sequence']} — {row['source_name']}; reported {row['reported_country_raw']}; "
            f"cell {row['assigned_cell_raw']}; centre {row['centre_country']}; claims {row['reported_sample_claim']}"
        )
        lines.append(f'<text x="20" y="{90 + 32 * index}">{escape(text)}</text>')
    lines.extend(["</g>", "</svg>"])
    return ("\n".join(lines) + "\n").encode()


def unresolved_html(product: dict[str, Any]) -> bytes:
    """Present every edge and unmatched row with private qualified evidence."""
    text = [
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Publication sequence claim review</title>',
        "<h1>Publication sequence and count-claim review</h1>",
        "<p>Private quarantined metadata review. Per-sequence rights, physical-core equivalence, historical workbook authentication and contribution to released estimates remain unresolved. Names, coordinate proximity and matching counts cannot authenticate a core. Do not sum publication claims with archive sample rows.</p>",
        "<h2>Support and units</h2><pre>"
        + escape(json.dumps(product["counts"], indent=2))
        + "</pre>",
        "<h2>Coordinate interpretation</h2><p>Written DMS rounding regions are conditional on the represented final seconds unit. They are not measurement accuracy or a verified common CRS. Every publication point inside that region remains a candidate; additional evidence is required, including where a single candidate remains. General numeric cells and binary decimal tails supply no supported measurement precision. The native source spelling, display format, edition and row remain in sequence-grid-bridge.csv.</p>",
        "<h2>All candidate and unmatched rows</h2><table><thead><tr><th>Publication</th><th>Rootsi</th><th>Claims</th><th>Relation and workbook</th><th>Identity, exposure and candidate evidence</th></tr></thead><tbody>",
    ]
    for row in product["claims"]:
        columns = [
            f"{row['publication_source_id']}: {row['publication_sequence']}",
            f"{row['rootsi_row']}: {row['rootsi_sequence']}",
            f"Publication {row['publication_sample_claim']} ({row['publication_count_status']}); Rootsi {row['rootsi_sample_claim']} ({row['rootsi_count_status']}); claim difference {row['claim_difference']}",
            f"{row['candidate_relation']}; {row['workbook_state']}",
            json.dumps(
                {
                    k: row[k]
                    for k in (
                        "candidate_rootsi_rows",
                        "candidate_publication_rows",
                        "external_publication_candidate_rows",
                        "coordinate_candidate_rootsi_rows",
                        "coordinate_identity_review",
                        "prior_exposure",
                    )
                },
                ensure_ascii=False,
                sort_keys=True,
            ),
        ]
        text.append(
            "<tr>"
            + "".join("<td>" + escape(value) + "</td>" for value in columns)
            + "</tr>"
        )
    text.extend(
        [
            "</tbody></table><h2>Input identities</h2><pre>"
            + escape(json.dumps(product["source_sha256"], indent=2))
            + "</pre>",
            "</html>",
        ]
    )
    return ("\n".join(text) + "\n").encode("utf-8")


def publish(
    repository: Path, output: Path, product: dict[str, Any], command: list[str]
) -> None:
    """Publish a new confined private bundle after every source check succeeds."""
    repository = repository.resolve(strict=True)
    destination = output if output.is_absolute() else repository / output
    parent = destination.parent.resolve(strict=True)
    artifacts = repository / "artifacts"
    if (
        artifacts.is_symlink()
        or destination.is_symlink()
        or destination.exists()
        or not parent.is_relative_to(artifacts.resolve(strict=True))
    ):
        raise ValueError(
            "A new ordinary directory under repository artifacts is required"
        )
    peers = {
        "sequence-grid-bridge.csv": csv_bytes(product["bridge"]),
        "boundary-cases.svg": boundary_svg(product["bridge"]),
        "sequence-count-balance.csv": csv_bytes(product["claims"]),
        "unresolved-links.html": unresolved_html(product),
        "country-crosstab.csv": csv_bytes(product["country_table"]),
    }
    metadata = {
        k: v
        for k, v in product.items()
        if k not in {"bridge", "claims", "country_table"}
    }
    metadata.update(
        schema_version="swedish-publication-bridge.v1",
        source_revision=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repository, text=True
        ).strip(),
        source_revision_scope="repository_HEAD_not_executing_code_or_clean_checkout_attestation",
        command=command,
        units={
            "bridge": "native worksheet rows; edition representations are not independent sequences",
            "counts": "reported sample claims with explicit missing states; not native observations",
            "grid": "published native LCGRID_ID and retained grid-centre frame",
        },
        geographic_relations=dict(
            Counter(r["geography_relation"] for r in product["bridge"])
        ),
        product_sha256={name: digest(raw) for name, raw in peers.items()},
    )
    peers["manifest.json"] = (
        json.dumps(metadata, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode()
    destination.mkdir(mode=0o700)
    for name, raw in peers.items():
        with new_artifact(repository, destination / name, Path(name).suffix) as stream:
            stream.write(raw)
    if any((destination / name).stat().st_mode & 0o077 for name in peers):
        raise ValueError("Private product permissions differ")


def main(argv: list[str] | None = None) -> int:
    """Generate the complete private publication bridge from pinned native sources."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "predecessor-receipt",
        "rootsi-metadata",
        "typed-review",
        "workbooks-root",
        "register",
        "output",
    ):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--register-sha256", required=True)
    args = parser.parse_args(argv)
    product = collect(
        args.repository,
        args.predecessor_receipt,
        args.rootsi_metadata,
        args.typed_review,
        args.workbooks_root,
        args.register,
        args.register_sha256,
    )
    import sys

    command = [
        "python",
        "-m",
        __spec__.name if __spec__ else __name__,
        *(sys.argv[1:] if argv is None else argv),
    ]
    publish(args.repository, args.output, product, command)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
