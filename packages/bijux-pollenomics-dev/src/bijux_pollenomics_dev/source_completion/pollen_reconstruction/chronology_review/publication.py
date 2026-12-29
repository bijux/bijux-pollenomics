"""Write and independently verify private Swedish chronology decision evidence."""

from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from html import escape
from io import StringIO
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.core.filesystem.namespaces import validate_regular_namespace
from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...swedish_source_use.neotoma_json import native_json_text
from .decisions import build_review
from .source import (
    COMPARISON_DATASETS,
    ReviewInputs,
    SourceReview,
    capture_review,
)

_MANIFEST = "manifest.json"
_MAX_PEER_BYTES = 16 * 1024 * 1024
_SWITCH_FIELDS = (
    "sample_id",
    "site_id",
    "collection_unit_id",
    "dataset_id",
    "chronology_ids",
    "claim_ids",
    "source_age_values",
    "historical_point_slots",
    "different_slots",
    "within_100_7700_bp",
    "crosses_catalogue_domain",
)


def _json(value: Any) -> bytes:
    return (native_json_text(value) + "\n").encode()


def _decision_rows(datasets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for dataset in datasets:
        owners = {
            key: dataset[key]
            for key in (
                "dataset_id",
                "site_id",
                "collection_unit_id",
                "registered_samples",
                "source_owner_disposition",
                "current_lra_admission_status",
                "source_status",
                "source_refusal",
                "source_header_present",
                "unidentified_model_headers",
                "collection_unit_default_reference",
                "joint_age_law",
                "selection",
            )
        }
        models = [
            {
                key: value
                for key, value in model.items()
                if key not in {"memberships", "endpoints"}
            }
            for model in dataset["models"]
        ]
        rows.extend(
            {**owners, **model}
            for model in models
            or [{"status": "source_models_unavailable", "chronology_id": None}]
        )
    return rows


def _parquet(rows: list[dict[str, Any]]) -> bytes:
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    fields = {
        "dataset_id": pa.string(),
        "site_id": pa.string(),
        "collection_unit_id": pa.string(),
        "registered_samples": pa.int64(),
        "source_owner_disposition": pa.string(),
        "current_lra_admission_status": pa.string(),
        "source_status": pa.string(),
        "source_refusal": pa.string(),
        "source_header_present": pa.bool_(),
        "unidentified_model_headers": pa.int64(),
        "collection_unit_default_reference": pa.string(),
        "joint_age_law": pa.string(),
        "selection": pa.string(),
        "chronology_id": pa.string(),
        "native_model_name": pa.string(),
        "native_model_age_type": pa.string(),
        "native_model_default_flag": pa.bool_(),
        "control_count": pa.int64(),
        "control_status": pa.string(),
        "source_sample_count": pa.int64(),
        "conditional_window_sample_count": pa.int64(),
        "status": pa.string(),
    }
    table = pa.Table.from_pylist(rows, schema=pa.schema(list(fields.items())))
    stream = pa.BufferOutputStream()
    pq.write_table(table, stream, compression="snappy", use_dictionary=False)
    return bytes(stream.getvalue().to_pybytes())


def _switch_csv(rows: list[dict[str, Any]]) -> bytes:
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=_SWITCH_FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                key: value if isinstance(value, str) else native_json_text(value)
                for key, value in row.items()
            }
        )
    return stream.getvalue().encode()


def _svg(datasets: list[dict[str, Any]]) -> bytes:
    height = 88 + 25 * len(datasets)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="720" height="{height}" viewBox="0 0 720 {height}" role="img" aria-labelledby="title description">',
        '<title id="title">Swedish source chronology alternatives</title>',
        '<desc id="description">Model counts by native dataset. Scientific chronology remains unresolved for each dataset.</desc>',
        f'<rect width="720" height="{height}" fill="white"/>',
        '<g font-family="sans-serif" fill="#182733">',
        '<text x="20" y="30" font-size="19">Swedish source chronology alternatives</text>',
        '<text x="20" y="55">Dataset</text><text x="214" y="55">Source models</text>',
        '<text x="393" y="55">Conditional point models</text><text x="579" y="55">Paired models</text>',
        '<path d="M20 64H699" stroke="#bcc8ce"/>',
    ]
    for position, row in enumerate(datasets):
        support = row["common_support"]
        y = 85 + position * 25
        for x, label in (
            (20, escape(row["dataset_id"])),
            (214, len(row["models"]) + row["unidentified_model_headers"]),
            (393, len(support["conditional_model_ids"])),
            (579, len(support["models_supporting_both_windows"])),
        ):
            out.append(f'<text x="{x}" y="{y}" font-size="13">{label}</text>')
    return ("\n".join([*out, "</g>", "</svg>"]) + "\n").encode()


def _products(source: SourceReview) -> dict[str, bytes]:
    review = build_review(source)
    cohorts = review["datasets"]
    peers = {
        "chronology-decisions.parquet": _parquet(_decision_rows(cohorts)),
        "alternative-counts.svg": _svg(cohorts),
        "age-switches.csv": _switch_csv(review["switches"]),
        "endpoint-support.json": _json(
            {
                "window_rule": "source calendar BP points in [0,100) and [100,350); no age posterior",
                "datasets": cohorts,
            }
        ),
        "source-support.json": _json(
            {
                key: {
                    name: value for name, value in dataset.items() if name != "samples"
                }
                for key, dataset in sorted(source.chronologies.items())
            }
        ),
    }
    peers[_MANIFEST] = _json(
        {
            "schema": "swedish-chronology-decision-records.v2",
            "source": source.provenance,
            "decision_dataset_ids": [row["dataset_id"] for row in cohorts],
            "historical_comparison_dataset_ids": sorted(COMPARISON_DATASETS),
            "counts": review["counts"],
            "scope": "private conditional source chronology support; chronology selection, joint age law and mixing remain unresolved",
            "product_sha256": {
                name: sha256(value).hexdigest() for name, value in sorted(peers.items())
            },
        }
    )
    return peers


def publish(repository: Path, output: Path, inputs: ReviewInputs) -> str:
    """Publish the fresh private source comparison and return its manifest digest."""
    root = repository.resolve(strict=True)
    output = require_absent_artifact_output(
        root, output if output.is_absolute() else root / output
    )
    parent = output.parent.stat(follow_symlinks=False)
    source = capture_review(inputs)
    peers = _products(source)
    with OwnedTreeWriter(
        output,
        max_bytes=sum(map(len, peers.values())),
        max_files=len(peers),
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        for name, value in sorted(peers.items()):
            writer.write_bytes(name, value)
        source.assert_unchanged()
        writer.validate_publication_attachment(output)
    return sha256(peers[_MANIFEST]).hexdigest()


def verify(output: Path, trusted_manifest_sha256: str, inputs: ReviewInputs) -> None:
    """Check every peer against independently re-authorized source relationships."""
    output = output.absolute()
    manifest_bytes = read_regular_file(output / _MANIFEST, max_bytes=_MAX_PEER_BYTES)
    if sha256(manifest_bytes).hexdigest() != trusted_manifest_sha256:
        raise ValueError("Chronology review manifest differs from its trusted pin")
    source = capture_review(inputs)
    expected = _products(source)
    validate_regular_namespace(
        output,
        set(expected),
        max_files=len(expected),
        max_bytes=len(expected) * _MAX_PEER_BYTES,
    )
    for name, body in sorted(expected.items()):
        path = output / name
        if path.stat(follow_symlinks=False).st_mode & 0o077:
            raise ValueError(f"Chronology review peer is not private: {name}")
        if read_regular_file(path, max_bytes=_MAX_PEER_BYTES) != body:
            raise ValueError(
                f"Chronology review differs from independently authorized source: {name}"
            )
    source.assert_unchanged()


def main(argv: list[str] | None = None) -> int:
    """Run the private chronology producer or independently verify its evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("publish", "verify"))
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    for name in (
        "raw-root",
        "normalized-root",
        "register",
        "screen",
        "authority",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--capture-sha256", required=True)
    parser.add_argument("--trusted-manifest-sha256")
    args = parser.parse_args(argv)
    if (args.operation == "verify") != (args.trusted_manifest_sha256 is not None):
        parser.error("The trusted manifest pin is required only for verification")
    inputs = ReviewInputs(
        args.raw_root,
        args.normalized_root,
        args.register,
        args.register_sha256,
        args.screen,
        args.authority,
        args.capture_sha256,
    )
    if args.operation == "publish":
        digest = publish(args.repository, args.output, inputs)
    else:
        output = (
            args.output if args.output.is_absolute() else args.repository / args.output
        )
        digest = args.trusted_manifest_sha256
        verify(output, digest, inputs)
    print(native_json_text({"manifest_sha256": digest, "operation": args.operation}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
