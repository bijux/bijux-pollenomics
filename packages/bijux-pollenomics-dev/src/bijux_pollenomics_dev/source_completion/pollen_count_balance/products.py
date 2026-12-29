"""Publish a confined private count-custody audit and its source limitations."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Sequence
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
from typing import Any, cast
from xml.etree import ElementTree as ET

from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

from ...ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...ci.report_rebuild.contracts import ReportRebuildError
from .schema import OBSERVATION_TEXT, SAMPLE_INTEGERS, SAMPLE_TEXT, SOURCE_JSON
from .source import collect


def exclusions_svg(product: dict[str, Any]) -> bytes:
    """Display observation-row partitions without calling observations grains."""
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": "0 0 1000 390",
            "role": "img",
        },
    )
    ET.SubElement(
        svg, "title"
    ).text = "Registered Swedish source observation accounting"
    ET.SubElement(
        svg, "desc"
    ).text = "Exclusive observation-row categories; numeric candidates are not approved pollen denominators or measured grains."
    ET.SubElement(svg, "metadata").text = json.dumps(
        {
            "register_sha256": product["register_sha256"],
            "source_snapshot_id": product["source_snapshot_id"],
            "units": "observation rows",
        },
        sort_keys=True,
    )
    lines = [
        f"Register frame: {product['counts']['samples']} samples / {product['counts']['observations']} observation rows",
        "Country assignment is retained separately from source membership.",
        *[
            f"{key}: {value} observation rows"
            for key, value in sorted(product["accounting_dispositions"].items())
        ],
        "Terrestrial denominators: not admitted. Count uses: source-specific; blocked values remain null.",
        "Native and digitized units remain separate; missing or fractional values are not rounded.",
    ]
    for index, line in enumerate(lines):
        ET.SubElement(
            svg,
            "text",
            {
                "x": "20",
                "y": str(35 + 35 * index),
                "font-family": "sans-serif",
                "font-size": "17",
            },
        ).text = line
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def csv_bytes(
    rows: list[dict[str, Any]], *, columns: Sequence[str] | None = None
) -> bytes:
    """Keep structured source notes as JSON cells rather than losing distinctions."""
    fields = (
        sorted({key for row in rows for key in row})
        if columns is None
        else list(columns)
    )
    if len(set(fields)) != len(fields) or any(
        not isinstance(field, str) or not field for field in fields
    ):
        raise ValueError("CSV columns must be distinct nonempty names")
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                key: json.dumps(value, ensure_ascii=False, sort_keys=True)
                if isinstance(value, (dict, list, tuple, bool))
                else value
                for key, value in row.items()
            }
        )
    return stream.getvalue().encode()


def parquet_bytes(
    rows: list[dict[str, Any]], metadata: dict[str, Any], *, kind: str
) -> bytes:
    """Encode the private source ledger with explicit provenance metadata."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    if kind == "sample":
        schema = pa.schema(
            [
                *(pa.field(key, pa.string()) for key in SAMPLE_TEXT),
                *(pa.field(key, pa.int64()) for key in SAMPLE_INTEGERS),
            ]
        )
        encoded = rows
    elif kind == "observation":
        schema = pa.schema(
            [
                *(pa.field(key, pa.string()) for key in OBSERVATION_TEXT),
                *(pa.field(key + "_json", pa.string()) for key in SOURCE_JSON),
                pa.field("reader_count_reasons", pa.list_(pa.string())),
            ]
        )
        encoded = [
            {
                **{key: row[key] for key in OBSERVATION_TEXT},
                **{
                    key + "_json": json.dumps(
                        row[key], ensure_ascii=False, sort_keys=True
                    )
                    for key in SOURCE_JSON
                },
                "reader_count_reasons": row["reader_count_reasons"],
            }
            for row in rows
        ]
    else:
        raise ValueError("Unknown private count ledger kind")
    table = pa.Table.from_pylist(encoded, schema=schema).replace_schema_metadata(
        {b"bijux.pollen_count_balance": json.dumps(metadata, sort_keys=True).encode()}
    )
    stream = pa.BufferOutputStream()
    pq.write_table(table, stream, compression="zstd")
    return cast(bytes, stream.getvalue().to_pybytes())


def publish(
    repository: Path, output: Path, product: dict[str, Any], command: list[str]
) -> dict[str, Any]:
    """Write only private audit peers; the call confers no analytical/export permission."""
    root = repository.resolve(strict=True)
    destination = output if output.is_absolute() else root / output
    try:
        destination = require_absent_artifact_output(root, destination)
    except ReportRebuildError as error:
        raise ValueError(
            "A new ordinary directory under repository artifacts is required"
        ) from error
    parent = destination.parent.stat(follow_symlinks=False)
    parent_identity = (parent.st_dev, parent.st_ino)
    metadata = {
        key: value
        for key, value in product.items()
        if key not in {"samples", "observations", "denominator_constraints"}
    }
    metadata.update(
        schema_version="swedish-pollen-count-balance.v1",
        repository_revision=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip(),
        revision_scope="repository_HEAD_not_executing_code_or_clean_checkout_attestation",
        command=command,
        rights_status="per_source_count_grants_and_explicit_refusals",
        output_scope="private_count_accounting_no_public_coordinate_or_scientific_admission",
        units={
            "rows": "source observation occurrences, not grains",
            "values": "literal source units; exact decimal/fraction representations",
            "samples": "native sample IDs within the identified register",
        },
        source_definitions={
            "primary_terrestrial_sum": "unresolved; candidate integer eligibility does not establish it",
            "fractional_origin": "unresolved; hypotheses are not source findings",
            "digitized_values": "back-calculated source values, not recovered original integer counts",
        },
    )
    peers = {
        "sample-count-balance.parquet": parquet_bytes(
            product["samples"], metadata, kind="sample"
        ),
        "observation-ledger.parquet": parquet_bytes(
            product["observations"], metadata, kind="observation"
        ),
        "denominator-constraints.csv": csv_bytes(product["denominator_constraints"]),
        "exclusions.svg": exclusions_svg(product),
    }
    metadata["product_sha256"] = {
        name: sha256(data).hexdigest() for name, data in peers.items()
    }
    metadata["fractional_pollen_sample_count"] = sum(
        row["fractional_pollen_rows"] is not None and row["fractional_pollen_rows"] > 0
        for row in product["samples"]
    )
    metadata["sample_screen_partitions"] = dict(
        Counter(row["retained_screen_status"] for row in product["samples"])
    )
    peers["manifest.json"] = (
        json.dumps(metadata, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode()
    with OwnedTreeWriter(
        destination,
        max_bytes=sum(len(data) for data in peers.values()),
        max_files=len(peers),
        private=True,
        expected_parent=parent_identity,
    ) as writer:
        for name, data in peers.items():
            writer.write_bytes(name, data)
        writer.validate_publication_attachment(destination)
    if any((destination / name).stat().st_mode & 0o077 for name in peers):
        raise ValueError("Private count audit permissions differ")
    return metadata


def main(argv: list[str] | None = None) -> int:
    """Create a private source-accounting bundle from declared retained inputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--raw-root", type=Path, required=True)
    parser.add_argument("--normalized-root", type=Path, required=True)
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--retained-screen", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--capture-receipt", type=Path, required=True)
    parser.add_argument("--trusted-capture-sha256", required=True)
    parser.add_argument("--public-responses", type=Path, required=True)
    parser.add_argument("--historical-records", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    product = collect(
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
    command = [
        "python",
        "-m",
        __spec__.name if __spec__ else __name__,
        *(sys.argv[1:] if argv is None else argv),
    ]
    manifest = publish(args.repository, args.output, product, command)
    print(
        json.dumps(
            {
                "counts": manifest["counts"],
                "manifest_sha256": sha256(
                    (
                        (
                            args.output
                            if args.output.is_absolute()
                            else args.repository / args.output
                        )
                        / "manifest.json"
                    ).read_bytes()
                ).hexdigest(),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
