"""Publish private whole-model source scenarios with explicit scientific limits."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import subprocess
import sys
from typing import Any, cast
from xml.etree import ElementTree as ET

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import OwnedTreeWriter, read_regular_file
from bijux_pollenomics.core.filesystem.namespaces import validate_regular_namespace

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...pollen_count_balance.products import csv_bytes
from ...swedish_source_use.purposes import CHRONOLOGY_SCENARIOS
from .review import build_review
from .source_capture import assert_authority_inventory, capture_scenarios


def decision_parquet(rows: list[dict[str, Any]], metadata: dict[str, Any]) -> bytes:
    """Preserve heterogeneous refusal/model rows with a complete explicit schema."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    text = (
        "dataset_id",
        "site_id",
        "collection_unit_id",
        "chronology_id",
        "status",
        "reason",
        "selection",
        "selection_rationale",
        "source_model_name",
        "source_model_age_type",
        "control_status",
        "age_units",
        "bounds_semantics",
    )
    integers = ("source_sample_count", "sample_point_windows", "control_count")
    schema = pa.schema(
        [
            *(pa.field(key, pa.string()) for key in text),
            *(pa.field(key, pa.int64()) for key in integers),
            pa.field("source_default", pa.bool_()),
            pa.field("source_record_json", pa.string()),
        ]
    )
    encoded = []
    for row in rows:
        value = {key: row.get(key) for key in (*text, *integers, "source_default")}
        value["source_record_json"] = _json(row).decode().rstrip()
        encoded.append(value)
    table = pa.Table.from_pylist(encoded, schema=schema).replace_schema_metadata(
        {b"bijux.chronology_scenarios": _json(metadata)}
    )
    stream = pa.BufferOutputStream()
    pq.write_table(table, stream, compression="zstd")
    return cast(bytes, stream.getvalue().to_pybytes())


def _lines_svg(title: str, limits: str, lines: list[str]) -> bytes:
    """Render labelled source alternatives without connecting missing estimates."""
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"0 0 1650 {150 + 30 * len(lines)}",
            "role": "img",
        },
    )
    ET.SubElement(svg, "title").text = title
    ET.SubElement(svg, "desc").text = limits
    for index, line in enumerate((title, limits, *lines)):
        ET.SubElement(
            svg,
            "text",
            {
                "x": "20",
                "y": str(35 + 30 * index),
                "font-family": "sans-serif",
                "font-size": "16" if index < 2 else "13",
            },
        ).text = line
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def _csv(rows: list[dict[str, Any]], required: tuple[str, ...]) -> bytes:
    """Keep the declared empty-table schema and every later optional field."""
    fields = sorted(set(required) | {key for row in rows for key in row})
    return csv_bytes(json.loads(_json(rows)), columns=fields)


def _support_count(value: Any) -> str:
    """Keep unavailable support distinct from an observed zero."""
    if value is None:
        return "unavailable"
    if type(value) is not int or value < 0:
        raise ValueError("Source support counts must be nonnegative integers or null")
    return str(value)


def build_products(
    report: dict[str, Any], metadata: dict[str, Any], *, model_inventory: dict[str, Any]
) -> dict[str, bytes]:
    """Retain each model, refused comparison and finite assignment witness."""
    if report["source_use_purpose"] != CHRONOLOGY_SCENARIOS:
        raise ValueError("A chronology-scenarios source transaction is required")
    # Validate the complete review before a serializer could silently admit NaN.
    _json(report)
    decisions = report["decisions"]
    alternatives = report["site_alternatives"]
    model_lines = [
        f"{row['dataset_id']} | {row.get('chronology_id') or 'unavailable model'} | "
        f"{row['status']} | source samples {_support_count(row.get('source_sample_count'))} | "
        f"point-window samples {_support_count(row.get('sample_point_windows'))}"
        for row in decisions
    ]
    sign_lines = [
        f"{row['site_id']} | {row['dataset_id']} | {row['status']} | "
        + " ; ".join(
            f"{profile['chronology_id']}: {profile['direction'] or 'unavailable'}"
            for profile in row["profiles"]
        )
        for row in alternatives
    ]
    endpoint = report["historical_endpoints"]
    peers = {
        "chronology-decisions.parquet": decision_parquet(decisions, metadata),
        "model-memberships.csv": _csv(
            report["memberships"],
            ("dataset_id", "chronology_id", "sample_id", "status"),
        ),
        "age-switches.csv": _csv(
            report["age_switches"],
            ("dataset_id", "sample_id", "chronology_ids", "different_slots"),
        ),
        "source-panel-directions.csv": _csv(
            report["indicator_profiles"],
            ("dataset_id", "chronology_id", "status", "difference"),
        ),
        "site-alternatives.csv": _csv(
            alternatives, ("dataset_id", "site_id", "status", "profiles")
        ),
        "endpoint-witnesses.csv": _csv(
            endpoint["pairs"],
            ("dataset_id", "chronology_id", "older", "younger", "pattern"),
        ),
        "unbound-age-claims.json": _json(report["unbound_age_claims"]),
        "native-model-inventory.json": _json(model_inventory),
        "source-control-account.json": _json(report["source_control_account"]),
        "endpoint-support-witnesses.json": _json(report["endpoint_support_witnesses"]),
        "endpoint-transitions.csv": _csv(
            report["endpoint_support_witnesses"]["transitions"],
            ("dataset_id", "site_id", "collection_unit_id", "endpoint", "status"),
        ),
        "synthetic-mixing-control.json": _json(report["synthetic_mixing_control"]),
        "physical-mixing-refusals.csv": _csv(
            report["physical_mixing_refusals"],
            ("dataset_id", "site_id", "collection_unit_id", "country_code", "status"),
        ),
        "catalogue-time-rule.json": _json(report["catalogue_time_rule"]),
        "source-point-endpoint-consensus.json": _json(
            report["source_point_endpoint_consensus"]
        ),
        "joint-cover-direction-outer-bound.json": _json(
            report["joint_cover_direction_outer_bound"]
        ),
        "review-status.json": _json(
            {
                key: value
                for key, value in report.items()
                if key
                not in {
                    "decisions",
                    "memberships",
                    "unbound_age_claims",
                    "age_switches",
                    "indicator_profiles",
                    "site_alternatives",
                    "historical_endpoints",
                    "catalogue_time_rule",
                    "source_control_account",
                    "endpoint_support_witnesses",
                    "synthetic_mixing_control",
                    "physical_mixing_refusals",
                    "source_point_endpoint_consensus",
                }
            }
        ),
        "assignment-witnesses.json": _json(
            {
                "bounds": report["paired_bounds"],
                "excluded_native_units": report["excluded_native_units"],
                "assigned_source_site_outer_bounds": report[
                    "assigned_source_site_outer_bounds"
                ],
                "scope": report["scope"],
            }
        ),
        "source-refusals.json": _json(
            {
                "historical_profiles": report["refused_historical_profiles"],
                "excluded_native_units": report["excluded_native_units"],
                "conflicting_defaults": report["conflicting_default_flags"],
                "unresolved_default_types": report["unresolved_default_type_datasets"],
                "open_land_directions": report["open_land_direction_status"],
            }
        ),
        "alternative-counts.svg": _lines_svg(
            "Native source models and time-rule support",
            "Rows are model alternatives, not independent samples. No source default is selected; missing ages are not BP zero.",
            model_lines,
        ),
        "sign-stability.svg": _lines_svg(
            "Conditional historical source-panel directions by whole chronology",
            "Unreviewed cereal lookup / reported pollen NISP panel; not original terrestrial sums, modeled OL/AL, vegetation cover or probabilities.",
            sign_lines or ["No supported alternative comparison is available."],
        ),
    }
    peers["index.html"] = _index(report, metadata, [*peers, "manifest.json"])
    return peers


def _decimal_json(value: Any) -> dict[str, str]:
    """Encode finite source decimals without binary-float rounding."""
    if not isinstance(value, Decimal):
        raise TypeError(f"Unsupported private source value: {type(value).__name__}")
    if not value.is_finite():
        raise ValueError("Non-finite source decimal cannot be published")
    return {"decimal_token": str(value)}


def _json(value: Any) -> bytes:
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
            allow_nan=False,
            default=_decimal_json,
        )
        + "\n"
    ).encode()


def _index(
    report: dict[str, Any], metadata: dict[str, Any], products: list[str]
) -> bytes:
    status = Counter(row["status"] for row in report["decisions"])
    supported = next(
        (
            row
            for row in report["indicator_profiles"]
            if row["status"] == "conditional_source_panel_comparison"
        ),
        None,
    )
    unavailable = next(
        (row for row in report["decisions"] if row.get("chronology_id") is None), None
    )
    rows = [
        '<!doctype html><html lang="en"><meta charset="utf-8">',
        "<title>Swedish source chronology alternatives</title>",
        "<h1>Swedish source chronology alternatives</h1>",
        '<nav aria-label="Private review products"><ul>'
        + "".join(
            f'<li><a href="{escape(name, quote=True)}">{escape(name)}</a></li>'
            for name in products
        )
        + "</ul></nav>",
        "<p>Private source review. Whole-model alternatives are unweighted and unselected. "
        "Source default flags and matching age labels do not establish calibration, physical-core "
        "independence or scientific admission. Unreported and missing support remain unavailable.</p>",
        "<p>The historical cereal lookup and reported pollen NISP denominator are provisional. "
        "Their conditional directions are not modeled LandClim OL/AL, vegetation cover or cultivation. "
        "Qualified open-land directions remain unavailable.</p>",
        "<h2>Declared source frame</h2><pre>"
        + escape(json.dumps(metadata["registered_frame"], indent=2, sort_keys=True))
        + "</pre>",
        "<h2>Supported and unavailable examples</h2><pre>"
        + escape(
            json.dumps(
                {
                    "conditional_source_panel": supported,
                    "unavailable_source_model": unavailable,
                },
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
            )
        )
        + "</pre>",
        "<h2>Time rule and modeled-cover limits</h2><pre>"
        + escape(
            _json(
                {
                    "catalogue_time_rule": {
                        key: value
                        for key, value in report["catalogue_time_rule"].items()
                        if key != "sample_rows"
                    },
                    "joint_cover_direction_outer_bound": report[
                        "joint_cover_direction_outer_bound"
                    ],
                }
            ).decode()
        )
        + "</pre>",
        "<p>The modeled-cover outer bound excludes no direction pair and has no data-derived precision. It is not an estimate of national cover change.</p>",
        "<h2>Reported dating controls and unresolved physical support</h2><pre>"
        + escape(
            _json(
                {
                    "model_occurrences": len(
                        report["source_control_account"]["models"]
                    ),
                    "control_occurrences": len(
                        report["source_control_account"]["controls"]
                    ),
                    "unit_records": len(
                        report["source_control_account"]["unit_presence"]
                    ),
                    "scope": report["source_control_account"]["scope"],
                }
            ).decode()
        )
        + "</pre>",
        "<p>Literal material labels, reservoir fields and model settings remain in the per-control account. They do not independently establish correction units or application, measured mixing depth, accumulation rates or physical-core independence.</p>",
        "<h2>Model and comparison support</h2><pre>"
        + escape(
            json.dumps(
                {
                    "model_statuses": dict(sorted(status.items())),
                    "summary": report["summary"],
                    "paired_bounds": report["paired_bounds"],
                },
                indent=2,
                sort_keys=True,
            )
        )
        + "</pre>",
        "<p>Catalogue sensitivity uses 100 ≤ source point BP &lt; 7700, independently of "
        "the 25 native windows. A sample at 100 BP belongs to [100,350), not [0,100). "
        "Raw radiocarbon ages are not supplied to calibrated bins. Sediment mixing, material "
        "offsets and thickness-to-duration conversion require their own source evidence.</p>",
    ]
    rows.append("</html>")
    return ("\n".join(rows) + "\n").encode()


def _publish(
    repository: Path,
    output: Path,
    report: dict[str, Any],
    capture: dict[str, Any],
    command: list[str],
    *,
    expected_parent: tuple[int, int] | None = None,
    validate_source: Callable[[], None],
) -> dict[str, Any]:
    """Install private peers; formatting is not a source-use permission grant."""
    root = repository.resolve(strict=True)
    destination = require_absent_artifact_output(
        root, output if output.is_absolute() else root / output
    )
    parent = destination.parent.stat(follow_symlinks=False)
    identity = parent.st_dev, parent.st_ino
    if expected_parent is not None and identity != expected_parent:
        raise ValueError("Chronology publication parent changed")
    counts = capture["counts"]
    if capture["source_use_purpose"] != report["source_use_purpose"]:
        raise ValueError("Source transaction and chronology review purposes differ")
    metadata = {
        "schema_version": "swedish-source-chronology-scenarios.v1",
        "repository_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip(),
        "revision_scope": "repository HEAD, not independent executing-code authentication",
        "command": command,
        "source_snapshot_id": counts["source_snapshot_id"],
        "source_input_records": counts["source_inputs"],
        "register_sha256": counts["register_sha256"],
        "retained_screen_sha256": counts["retained_screen_sha256"],
        "historical_lookup_sha256": capture["historical_lookup_sha256"],
        "historical_reference": capture["historical_reference"],
        "historical_reference_comparison_scope": "Selected age, observation, profile-window and endpoint-witness fields only; the archive default-reference column is not verified or authorized by this comparison.",
        "registered_frame": {
            "counts": counts["counts"],
            "countries": counts["countries"],
        },
        "source_use": {
            "purpose": capture["source_use_purpose"],
            "authority_inventory": capture.get("authority_inventory", {}),
            "counts": counts["source_use"],
            "chronology_assessments": {
                key: value
                for key, value in capture["age_authority"].items()
                if key not in {"ages", "model_inventory", "age_field_states"}
            },
        },
        "units": {
            "ages": "native claim type and BP datum; no inferred calibration",
            "counts": "literal reported pollen NISP reader candidates, not an original terrestrial sum",
            "differences": "exact rational source-panel fractions; not vegetation-cover change",
        },
        "summary": report["summary"],
        "scope": report["scope"],
        "source_value_encoding": "Finite Decimal values use a decimal_token JSON object retaining exact decimal value and scale; source hashes retain original bytes.",
        "public_release": "not authorized by this private publication",
    }
    peers = build_products(
        report, metadata, model_inventory=capture["age_authority"]["model_inventory"]
    )
    metadata["product_sha256"] = {
        name: sha256(raw).hexdigest() for name, raw in peers.items()
    }
    peers["manifest.json"] = _json(metadata)
    with OwnedTreeWriter(
        destination,
        max_bytes=sum(map(len, peers.values())),
        max_files=len(peers),
        private=True,
        expected_parent=identity,
    ) as writer:
        if destination.stat(follow_symlinks=False).st_mode & 0o077:
            raise ValueError("Chronology scenario directory is not private")
        for name, raw in peers.items():
            if name != "manifest.json":
                writer.write_bytes(name, raw)
        validate_source()
        if destination.stat(follow_symlinks=False).st_mode & 0o077:
            raise ValueError("Chronology scenario directory is not private")
        writer.write_bytes("manifest.json", peers["manifest.json"])
        writer.validate_publication_attachment(destination)
        if destination.stat(follow_symlinks=False).st_mode & 0o077:
            raise ValueError("Chronology scenario directory is not private")
    return metadata


@dataclass(frozen=True, slots=True)
class ScenarioInputs:
    """Pinned source and authority paths for a fresh scenario transaction."""

    raw_root: Path
    normalized_root: Path
    register: Path
    register_sha256: str
    retained_screen: Path
    policy: Path
    capture_receipt: Path
    trusted_capture_sha256: str
    public_responses: Path
    historical_records: Path | None
    historical_lookup: Path
    historical_lookup_sha256: str
    historical_reference: Path | None = None
    historical_reference_sha256: str | None = None


def _capture(inputs: ScenarioInputs) -> dict[str, Any]:
    return capture_scenarios(
        inputs.raw_root,
        inputs.normalized_root,
        inputs.register,
        inputs.register_sha256,
        inputs.retained_screen,
        policy=inputs.policy,
        capture_receipt=inputs.capture_receipt,
        trusted_capture_sha256=inputs.trusted_capture_sha256,
        public_responses=inputs.public_responses,
        historical_records=inputs.historical_records,
        historical_lookup=inputs.historical_lookup,
        historical_lookup_sha256=inputs.historical_lookup_sha256,
        historical_reference=inputs.historical_reference,
        historical_reference_sha256=inputs.historical_reference_sha256,
    )


def _validate(inputs: ScenarioInputs, capture: dict[str, Any]) -> None:
    verify_capture_inputs(
        capture,
        inputs.raw_root,
        inputs.normalized_root,
        [
            (inputs.register, inputs.register_sha256),
            (inputs.retained_screen, capture["counts"]["retained_screen_sha256"]),
            (inputs.historical_lookup, inputs.historical_lookup_sha256),
        ],
        inputs.historical_reference,
    )


def publish(
    repository: Path, output: Path, inputs: ScenarioInputs, command: list[str]
) -> dict[str, Any]:
    """Reauthorize concrete inputs before writing a private scenario product."""
    if type(inputs) is not ScenarioInputs:
        raise TypeError("Concrete scenario inputs are required")
    root = repository.resolve(strict=True)
    destination = require_absent_artifact_output(
        root, output if output.is_absolute() else root / output
    )
    parent = destination.parent.stat(follow_symlinks=False)
    capture = _capture(inputs)
    report = build_review(capture)
    _validate(inputs, capture)
    return _publish(
        root,
        destination,
        report,
        capture,
        command,
        expected_parent=(parent.st_dev, parent.st_ino),
        validate_source=lambda: _validate(inputs, capture),
    )


def verify(
    output: Path,
    trusted_manifest_sha256: str,
    *,
    inputs: ScenarioInputs,
) -> None:
    """Reauthorize the source, rebuild every peer and reopen the private output.

    A retained permission receipt is not a fresh authorization.
    """
    output = output.absolute()
    if type(inputs) is not ScenarioInputs:
        raise TypeError("Concrete scenario inputs are required")
    if output.stat(follow_symlinks=False).st_mode & 0o077:
        raise ValueError("Chronology scenario directory is not private")
    manifest_bytes = read_regular_file(
        output / "manifest.json", max_bytes=16 * 1024 * 1024
    )
    if sha256(manifest_bytes).hexdigest() != trusted_manifest_sha256:
        raise ValueError("Chronology scenario manifest differs from its trusted pin")
    metadata = json.loads(manifest_bytes)
    product_hashes = metadata.pop("product_sha256")
    capture = _capture(inputs)
    _validate(inputs, capture)
    report = build_review(capture)
    counts = capture["counts"]
    expected_source_use = {
        "purpose": capture["source_use_purpose"],
        "authority_inventory": capture.get("authority_inventory", {}),
        "counts": counts["source_use"],
        "chronology_assessments": {
            key: value
            for key, value in capture["age_authority"].items()
            if key not in {"ages", "model_inventory", "age_field_states"}
        },
    }
    expected = {
        "schema_version": "swedish-source-chronology-scenarios.v1",
        "source_snapshot_id": counts["source_snapshot_id"],
        "source_input_records": counts["source_inputs"],
        "register_sha256": counts["register_sha256"],
        "retained_screen_sha256": counts["retained_screen_sha256"],
        "historical_lookup_sha256": capture["historical_lookup_sha256"],
        "historical_reference": capture["historical_reference"],
        "registered_frame": {
            "counts": counts["counts"],
            "countries": counts["countries"],
        },
        "source_use": expected_source_use,
        "summary": report["summary"],
        "scope": report["scope"],
        "public_release": "not authorized by this private publication",
    }
    if any(_json(metadata.get(key)) != _json(value) for key, value in expected.items()):
        raise ValueError(
            "Chronology scenario differs from independently authorized source"
        )
    peers = build_products(
        report, metadata, model_inventory=capture["age_authority"]["model_inventory"]
    )
    if product_hashes != {name: sha256(raw).hexdigest() for name, raw in peers.items()}:
        raise ValueError(
            "Chronology scenario peer manifest differs from authorized source"
        )
    validate_regular_namespace(
        output,
        {*peers, "manifest.json"},
        max_files=len(peers) + 1,
        max_bytes=256 * 1024 * 1024,
    )
    for name, raw in peers.items():
        path = output / name
        if path.stat(follow_symlinks=False).st_mode & 0o077:
            raise ValueError("Chronology scenario peer is not private")
        if read_regular_file(path, max_bytes=128 * 1024 * 1024) != raw:
            raise ValueError(
                f"Chronology scenario peer differs from authorized source: {name}"
            )
    if (output / "manifest.json").stat(follow_symlinks=False).st_mode & 0o077:
        raise ValueError("Chronology scenario manifest is not private")
    _validate(inputs, capture)
    if (
        read_regular_file(output / "manifest.json", max_bytes=16 * 1024 * 1024)
        != manifest_bytes
    ):
        raise ValueError("Chronology scenario manifest changed during verification")
    if output.stat(follow_symlinks=False).st_mode & 0o077:
        raise ValueError("Chronology scenario directory is not private")


def verify_capture_inputs(
    capture: dict[str, Any],
    raw_root: Path,
    normalized_root: Path,
    pins: list[tuple[Path, str]],
    historical_reference: Path | None,
) -> None:
    """Recheck captured identities without reading a refused witness archive."""
    counts = capture["counts"]
    assert_authority_inventory(capture.get("authority_inventory", {}))
    current = read_neotoma_evidence(raw_root, normalized_root)
    if (
        current.input_records() != counts["source_inputs"]
        or current.manifest()["source_snapshot_id"] != counts["source_snapshot_id"]
    ):
        raise ValueError("Chronology source frame changed after capture")
    identities = [
        *pins,
        *(
            (Path(path), digest)
            for path, digest in counts["source_use"]["authority_input_sha256"].items()
        ),
    ]
    reference = capture["historical_reference"]
    if reference["status"] == "all_selected_native_scientific_witnesses_reproduced":
        if historical_reference is None:
            raise ValueError("Compared historical witness path is unavailable")
        identities.append((historical_reference, reference["archive_sha256"]))
    for path, digest in identities:
        if (
            sha256(read_regular_file(path, max_bytes=256 * 1024 * 1024)).hexdigest()
            != digest
        ):
            raise ValueError("Pinned chronology input changed after capture")


def main(argv: list[str] | None = None) -> int:
    """Capture authorized source classes before assembling chronology scenarios."""
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in (
        "repository",
        "raw-root",
        "normalized-root",
        "register",
        "retained-screen",
        "policy",
        "capture-receipt",
        "public-responses",
        "historical-lookup",
        "output",
    ):
        parser.add_argument("--" + flag, type=Path, required=True)
    for flag in (
        "register-sha256",
        "trusted-capture-sha256",
        "historical-lookup-sha256",
    ):
        parser.add_argument("--" + flag, required=True)
    parser.add_argument("--historical-records", type=Path)
    parser.add_argument("--historical-reference", type=Path)
    parser.add_argument("--historical-reference-sha256")
    parser.add_argument("--verify-manifest-sha256")
    args = parser.parse_args(argv)
    inputs = ScenarioInputs(
        args.raw_root,
        args.normalized_root,
        args.register,
        args.register_sha256,
        args.retained_screen,
        args.policy,
        args.capture_receipt,
        args.trusted_capture_sha256,
        args.public_responses,
        args.historical_records,
        args.historical_lookup,
        args.historical_lookup_sha256,
        args.historical_reference,
        args.historical_reference_sha256,
    )
    if args.verify_manifest_sha256 is not None:
        output = (
            args.output if args.output.is_absolute() else args.repository / args.output
        )
        verify(output, args.verify_manifest_sha256, inputs=inputs)
        print(json.dumps({"verified_manifest_sha256": args.verify_manifest_sha256}))
        return 0
    command = [
        "python",
        "-m",
        __spec__.name if __spec__ else __name__,
        *(sys.argv[1:] if argv is None else argv),
    ]
    metadata = publish(
        args.repository,
        args.output,
        inputs,
        command,
    )
    print(
        json.dumps(
            {
                "summary": metadata["summary"],
                "private_products": len(metadata["product_sha256"]),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
