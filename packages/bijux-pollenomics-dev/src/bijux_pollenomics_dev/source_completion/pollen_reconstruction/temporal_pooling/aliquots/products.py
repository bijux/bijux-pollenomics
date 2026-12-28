"""Publish and reopen the internal Swedish aliquot diagnostic bundle."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path
from typing import Any, cast
from xml.etree import ElementTree as ET

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

from bijux_pollenomics.core.filesystem import read_regular_file

from ....swedish_recent_ages.delivery import publish_bundle
from . import diagnostics, source
from .diagnostics import pool
from .source import InputRows, SourceRequest, read_inputs

_METADATA_KEY = b"bijux.swedish_pollen_pooling"
_WINDOW_FIELDS = pa.schema(
    [
        *(
            pa.field(k, pa.int64(), nullable=False)
            for k in (
                "dataset_id",
                "collection_unit_id",
                "chronology_id",
                "window_index",
                "aliquots",
            )
        ),
        *(
            pa.field(k, pa.float64(), nullable=False)
            for k in ("younger_cal_bp", "older_cal_bp_exclusive")
        ),
        *(
            pa.field(k, pa.string(), nullable=False)
            for k in (
                "status",
                "terrestrial_fraction_status",
                "time_weighted_status",
                "drop_status",
            )
        ),
        *(
            pa.field(k, pa.int64())
            for k in (
                "pooled_betula_nisp",
                "pooled_poaceae_nisp",
                "panel_nisp",
                "drop_sample_id",
            )
        ),
        *(
            pa.field(k, pa.string())
            for k in (
                "pooled_betula_fraction",
                "equal_aliquot_betula_fraction",
                "effective_aliquots",
                "largest_panel_fraction",
                "effective_age_cal_bp",
                "age_span_cal_bp",
                "after_drop_betula_fraction",
                "after_drop_effective_age_cal_bp",
                "drop_betula_fraction_difference",
                "drop_effective_age_difference_years",
            )
        ),
        pa.field(
            "dominant_sample_ids",
            pa.list_(pa.field("element", pa.int64())),
            nullable=False,
        ),
        pa.field("majority_from_one_aliquot", pa.bool_()),
    ]
)
_SAMPLE_FIELDS = pa.schema(
    [
        *(
            pa.field(k, pa.int64(), nullable=False)
            for k in (
                "dataset_id",
                "collection_unit_id",
                "sample_id",
                "analysis_unit_id",
                "chronology_id",
            )
        ),
        *(
            pa.field(k, pa.int64())
            for k in ("window_index", "betula_nisp", "poaceae_nisp")
        ),
        *(
            pa.field(k, pa.string(), nullable=False)
            for k in (
                "status",
                "source_use_status",
                "terrestrial_denominator_status",
                "source_count_method_status",
            )
        ),
        *(
            pa.field(k, pa.string())
            for k in (
                "chronology_claim_id",
                "source_age_cal_bp",
                "count_contribution_fraction",
            )
        ),
    ]
)


def _encoded(value: object) -> bytes:
    return (
        json.dumps(value, allow_nan=False, sort_keys=True, indent=2) + "\n"
    ).encode()


def _svg(windows: list[dict[str, Any]]) -> bytes:
    profiles: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for row in windows:
        profiles[(row["collection_unit_id"], row["chronology_id"])].append(row)
    height = 94 + 64 * len(profiles)
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"0 0 1010 {height}",
            "role": "img",
        },
    )
    ET.SubElement(
        svg, "title"
    ).text = "Largest aliquot share of pooled Betula and Poaceae counts"
    ET.SubElement(
        svg, "desc"
    ).text = "Rows show separate native core and chronology profiles. Bars show largest contributed fraction and gray crosses indicate absent count support."
    ET.SubElement(
        svg, "metadata"
    ).text = "Private diagnostic. Native NISP within the named two-taxon panel."
    ET.SubElement(svg, "rect", {"width": "100%", "height": "100%", "fill": "#fff"})
    draw = ET.SubElement(
        svg, "g", {"font-family": "sans-serif", "font-size": "13", "fill": "#1b2430"}
    )
    ET.SubElement(
        draw, "text", {"x": "18", "y": "25", "font-size": "19"}
    ).text = "Largest aliquot share of pooled Betula and Poaceae NISP"
    ET.SubElement(
        draw, "text", {"x": "18", "y": "48"}
    ).text = "0–100% per window. Red shows a majority contribution. Gray cross shows unavailable support."
    for profile_index, ((core, chronology), rows) in enumerate(
        sorted(profiles.items())
    ):
        baseline = 125 + 64 * profile_index
        ET.SubElement(
            draw, "text", {"x": "18", "y": str(baseline - 12)}
        ).text = f"Core {core} / model {chronology}"
        ET.SubElement(
            draw,
            "line",
            {
                "x1": "196",
                "x2": "992",
                "y1": str(baseline - 22),
                "y2": str(baseline - 22),
                "stroke": "#b2bac4",
                "stroke-dasharray": "3 4",
            },
        )
        for row in rows:
            index = row["window_index"]
            x = 196 + index * 32
            value = row["largest_panel_fraction"]
            if value is None:
                ET.SubElement(
                    draw,
                    "text",
                    {"x": str(x + 4), "y": str(baseline - 2), "fill": "#707984"},
                ).text = "×"
                continue
            fraction = Fraction(value)
            pixels = 44 * float(fraction)
            bar = ET.SubElement(
                draw,
                "rect",
                {
                    "x": str(x),
                    "y": f"{baseline - pixels:.3f}",
                    "width": "23",
                    "height": f"{pixels:.3f}",
                    "fill": "#a13423"
                    if row["majority_from_one_aliquot"]
                    else "#176985",
                },
            )
            ET.SubElement(
                bar, "title"
            ).text = f"{row['younger_cal_bp']} to <{row['older_cal_bp_exclusive']} cal BP: {100 * float(fraction):.2f}% of {row['panel_nisp']} panel NISP"
    ET.SubElement(
        draw, "text", {"x": "196", "y": str(height - 8)}
    ).text = "Declared calibrated BP window index, younger to older →"
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def _parquet(rows: list[dict[str, Any]], schema: Any, metadata: bytes) -> bytes:
    table = pa.Table.from_pylist(rows, schema=schema).replace_schema_metadata(
        {_METADATA_KEY: metadata}
    )
    stream = pa.BufferOutputStream()
    pq.write_table(table, stream, compression="zstd")
    return cast(bytes, stream.getvalue().to_pybytes())


def _metadata(
    inputs: InputRows, windows: list[dict[str, Any]], samples: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "schema_version": "swedish-literal-pollen-pooling.v1",
        "scope": "Private sensitivity on five retained cores, named point chronologies and literal Betula/Poaceae only.",
        "units": {
            "counts": "native source NISP",
            "ages": "calibrated years BP with AD 1950 datum",
            "ratios": "exact fractions represented as numerator/denominator or integer",
        },
        "source_identity": inputs.identity,
        "producer_sha256": {
            name: sha256(
                read_regular_file(Path(filename), max_bytes=128 * 1024)
            ).hexdigest()
            for name, filename in (
                ("source.py", source.__file__),
                ("diagnostics.py", diagnostics.__file__),
                ("products.py", __file__),
            )
        },
        "support": {
            "window_statuses": dict(Counter(row["status"] for row in windows)),
            "sample_memberships": dict(Counter(row["status"] for row in samples)),
            "dominant_windows": sum(
                row["majority_from_one_aliquot"] is True for row in windows
            ),
            "drop_statuses": dict(Counter(row["drop_status"] for row in windows)),
        },
        "policies": {
            "count_pool": "Sum native panel counts before normalization. Individual rows may contribute only once per named core and chronology.",
            "equal_aliquot": "Mean of the per-aliquot Betula fractions. Poaceae is the complement in both panel summaries.",
            "effective_aliquots": "Squared total panel count divided by sum of squared included aliquot panel counts.",
            "time": "Effective date uses count weights on named point ages. Sample intervals, regular-year effort and age uncertainty are not inferred.",
            "dominance": "A single aliquot strictly exceeds half the panel count. Where tied, the lowest native sample ID defines the deterministic drop and all ties remain listed.",
            "terrestrial": "Source investigator sums unavailable. Literal two-taxon fractions do not represent total terrestrial pollen, cereal or vegetation.",
        },
    }


def publish(repository: Path, destination: Path, inputs: InputRows) -> dict[str, Any]:
    """Publish the diagnostic peers atomically inside a private artifact directory."""
    windows, samples = pool(inputs)
    manifest = _metadata(inputs, windows, samples)
    data = _encoded(manifest)
    peers = {
        "pooled-counts.parquet": _parquet(windows, _WINDOW_FIELDS, data),
        "sample-dispositions.parquet": _parquet(samples, _SAMPLE_FIELDS, data),
        "dominance.svg": _svg(windows),
    }
    manifest["product_sha256"] = {
        key: sha256(body).hexdigest() for key, body in peers.items()
    }
    peers["manifest.json"] = _encoded(manifest)
    publish_bundle(repository, destination, peers)
    return manifest


def verify(repository: Path, bundle: Path, inputs: InputRows) -> dict[str, Any]:
    """Read private peers and reject coherent stale edits against rebuilt source rows."""
    owned = repository / "artifacts"
    if (
        bundle.is_symlink()
        or bundle.resolve() != bundle
        or not bundle.is_relative_to(owned)
        or bundle == owned
        or bundle.stat().st_mode & 0o077
    ):
        raise ValueError(
            "Pooling reader requires a physical private artifact directory"
        )
    expected_names = {
        "pooled-counts.parquet",
        "sample-dispositions.parquet",
        "dominance.svg",
        "manifest.json",
    }
    if {path.name for path in bundle.iterdir()} != expected_names or any(
        path.stat(follow_symlinks=False).st_mode & 0o077 for path in bundle.iterdir()
    ):
        raise ValueError("Private pooling artifact peer names or permissions differ")
    actual = {
        name: read_regular_file(bundle / name, max_bytes=4 * 1024 * 1024)
        for name in expected_names
    }
    windows, samples = pool(inputs)
    manifest = _metadata(inputs, windows, samples)
    for name, rows, schema in (
        ("pooled-counts.parquet", windows, _WINDOW_FIELDS),
        ("sample-dispositions.parquet", samples, _SAMPLE_FIELDS),
    ):
        table = pq.read_table(io.BytesIO(actual[name]))
        if (
            not table.schema.equals(
                schema.with_metadata({_METADATA_KEY: _encoded(manifest)}),
                check_metadata=True,
            )
            or table.to_pylist() != rows
        ):
            raise ValueError(f"Pooling source rows or schema differ: {name}")
    if actual["dominance.svg"] != _svg(windows):
        raise ValueError("Dominance figure differs from the checked windows")
    manifest["product_sha256"] = {
        key: sha256(actual[key]).hexdigest()
        for key in expected_names - {"manifest.json"}
    }
    if actual["manifest.json"] != _encoded(manifest):
        raise ValueError("Pooling manifest or peer identity differs")
    return manifest


def main() -> None:
    """Replay or verify the source-bound private pooling study."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("publish", "verify"))
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--chronology-source", required=True, type=Path)
    for name in (
        "raw",
        "relational",
        "register",
        "screen",
        "policy",
        "capture-receipt",
        "responses",
    ):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--capture-sha256", required=True)
    parser.add_argument("--historical-records", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    repository = args.repository.resolve(strict=True)
    inputs = read_inputs(
        repository,
        args.chronology_source.resolve(strict=True),
        SourceRequest(
            raw=args.raw.resolve(strict=True),
            relational=args.relational.resolve(strict=True),
            register=args.register.resolve(strict=True),
            register_sha256=args.register_sha256,
            retained_screen=args.screen.resolve(strict=True),
            policy=args.policy.resolve(strict=True),
            capture_receipt=args.capture_receipt.resolve(strict=True),
            capture_sha256=args.capture_sha256,
            responses=args.responses.resolve(strict=True),
            historical_records=args.historical_records,
        ),
    )
    action = publish if args.action == "publish" else verify
    result = action(repository, args.output.absolute(), inputs)
    print(
        json.dumps(
            {"support": result["support"], "product_sha256": result["product_sha256"]},
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
