"""Publish the private pre-fit receiver inventory from retained protocol custody."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...swedish_source_use.neotoma_json import native_json_text
from .receiver_geometry import assess_receiver_geometry
from .receiver_inventory import ReceiverInventory, load_receiver_inventory


def history_rows(inventory: ReceiverInventory) -> list[dict[str, Any]]:
    """Keep target owner, original workbook row and validity status separately."""
    return [
        {
            **asdict(claim.owner),
            "target_site_label": claim.source_site,
            "workbook_row": claim.row_number,
            "workbook_code": claim.workbook_code,
            "workbook_site_label": claim.workbook_site,
            "radius_source_literal": claim.source_radius_literal,
            "reported_static_radius_m": float(claim.geometry.magnitude),
            "source_sha256": claim.geometry.source_sha256,
            "source_restriction": claim.restriction,
            "source_chronology_top_reported_bp": claim.reported_top_bp,
            "source_chronology_bottom_reported_bp": claim.reported_bottom_bp,
            "static_profile_ids": list(claim.profile_ids),
            "owner_status": assess_receiver_geometry(
                claim.owner, None, (claim.geometry,)
            )[0].status,
            "geometry_valid_from_cal_bp": None,
            "geometry_valid_to_cal_bp_exclusive": None,
            "validity_status": "receiver_time_validity_unavailable",
            "shape_status": "receiver_shape_unqualified",
            "fit_radius_m": None,
        }
        for claim in inventory.associations
    ]


def _parquet(rows: list[dict[str, Any]], source_sha256: str) -> bytes:
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    table = pa.Table.from_pylist(rows)
    for name in (
        "geometry_valid_from_cal_bp",
        "geometry_valid_to_cal_bp_exclusive",
        "fit_radius_m",
    ):
        column = table.schema.get_field_index(name)
        table = table.set_column(column, name, pa.nulls(len(rows), type=pa.float64()))
    table = table.replace_schema_metadata(
        {
            b"source_protocol_sha256": source_sha256.encode(),
            b"purpose": b"private_prefit",
        }
    )
    stream = pa.BufferOutputStream()
    pq.write_table(table, stream, compression="snappy", use_dictionary=False)
    result = bytes(stream.getvalue().to_pybytes())
    if pq.read_table(pa.BufferReader(result)).to_pylist() != rows:
        raise ValueError("Receiver history does not round-trip its native associations")
    return result


def _timeline(rows: list[dict[str, Any]]) -> bytes:
    height = 94 + len(rows) * 23
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="850" height="{height}" viewBox="0 0 850 {height}" role="img" aria-labelledby="title description">',
        '<title id="title">Swedish receiver radius and age applicability</title>',
        '<desc id="description">Each original workbook association is listed once. No alternative has an authenticated time span or a qualified fit radius.</desc>',
        f'<rect width="850" height="{height}" fill="white"/>',
        '<g font-family="sans-serif" fill="#182733">',
        '<text x="22" y="29" font-size="19">Swedish receiver radius and age applicability</text>',
        '<text x="22" y="55" font-size="13">Target / reported source</text>',
        '<text x="508" y="55" font-size="13">Reported radius</text>',
        '<text x="648" y="55" font-size="13">Calendar-BP applicability</text>',
        '<path d="M22 64H822" stroke="#bcc8ce"/>',
    ]
    for offset, row in enumerate(rows):
        y = 86 + offset * 23
        target = escape(row["target_site_label"])
        source = escape(row["workbook_site_label"])
        radius = escape(row["radius_source_literal"])
        foreign = row["owner_status"] == "foreign_receiver_owner"
        status = "Foreign basin" if foreign else "Validity unavailable"
        out.extend(
            [
                f'<text x="22" y="{y}" font-size="12">{target} / {source}</text>',
                f'<text x="508" y="{y}" font-size="12">{radius} m</text>',
                f'<text x="648" y="{y}" font-size="12">{status}</text>',
            ]
        )
    return ("\n".join([*out, "</g>", "</svg>"]) + "\n").encode()


def publish_receiver_history(repository: Path, archive: Path, output: Path) -> str:
    """Write private, source-revision-bound peers and return the manifest SHA256."""
    root = repository.resolve(strict=True)
    destination = require_absent_artifact_output(
        root, output if output.is_absolute() else root / output
    )
    anchor = destination.parent.stat(follow_symlinks=False)
    inventory = load_receiver_inventory(root, archive)
    rows = history_rows(inventory)
    peers = {
        "basin-history.parquet": _parquet(rows, inventory.protocol_sha256),
        "radius-timeline.svg": _timeline(rows),
    }
    eligible = sum(row["fit_radius_m"] is not None for row in rows)
    manifest = {
        "schema": "swedish-prefit-receiver-geometry.v1",
        "source_descriptor_sha256": inventory.descriptor_sha256,
        "source_snapshot_sha256": inventory.snapshot_sha256,
        "source_protocol_sha256": inventory.protocol_sha256,
        "profiles": [asdict(profile) for profile in inventory.profiles],
        "native_unit_count": len(
            {profile.owner.collection_unit_id for profile in inventory.profiles}
        ),
        "profile_count": len(inventory.profiles),
        "association_count": len(rows),
        "geometry_eligible_association_count": eligible,
        "geometry_excluded_association_count": len(rows) - eligible,
        "association_owner_dispositions": dict(
            Counter(row["owner_status"] for row in rows)
        ),
        "scope": "private workbook association and static scenario inventory; no fit or publication authorization",
        "validity_rule": "A qualified physical receiver and an explicitly valid shape must cover the entire closed sample support within one half-open calendar-BP validity interval.",
        "products": {name: sha256(value).hexdigest() for name, value in peers.items()},
    }
    peers["geometry-manifest.json"] = native_json_text(manifest).encode()
    with OwnedTreeWriter(
        destination,
        max_bytes=sum(map(len, peers.values())),
        max_files=len(peers),
        private=True,
        expected_parent=(anchor.st_dev, anchor.st_ino),
    ) as writer:
        for name, content in sorted(peers.items()):
            writer.write_bytes(name, content)
        writer.validate_publication_attachment(destination)
    return sha256(peers["geometry-manifest.json"]).hexdigest()


def main(argv: list[str] | None = None) -> int:
    """Produce geometry evidence without loading fitted outputs or authorizing a fit."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--receiver-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    digest = publish_receiver_history(
        args.repository, args.receiver_archive, args.output
    )
    print(json.dumps({"geometry_manifest_sha256": digest}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
