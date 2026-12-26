"""Build a private, source-qualified Swedish counting-protocol review."""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from typing import Any, cast
from xml.etree import ElementTree as ET

from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ....ci.report_rebuild.contracts import ReportRebuildError
from ...pollen_count_balance.products import csv_bytes
from ...pollen_count_balance.source import collect
from .inventory import build_inventory
from .stopping import compare_stopping_rules


def _figure(rows: list[dict[str, Any]], *, metric: str) -> bytes:
    if metric not in {"detection", "bias"}:
        raise ValueError("Unknown controlled-model metric")
    maximum = 1.0 if metric == "detection" else 0.12
    label = (
        "Detection probability"
        if metric == "detection"
        else "Bias of naive target fraction"
    )
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": "0 0 800 420",
            "role": "img",
            "aria-label": f"Controlled {metric} under three stated stopping models",
        },
    )
    ET.SubElement(
        svg, "text", {"x": "20", "y": "25"}
    ).text = f"Controlled {metric}, not measured Swedish protocols"
    ET.SubElement(
        svg, "line", {"x1": "60", "y1": "70", "x2": "60", "y2": "370", "stroke": "#333"}
    )
    ET.SubElement(
        svg,
        "line",
        {"x1": "60", "y1": "370", "x2": "360", "y2": "370", "stroke": "#333"},
    )
    for fraction in (0.0, 0.5, 1.0):
        y = 370 - 300 * fraction
        ET.SubElement(
            svg, "text", {"x": "15", "y": str(y + 4)}
        ).text = f"{fraction * maximum:.2f}"
    for index, tick_label in enumerate(("0.001", "0.01", "0.05")):
        ET.SubElement(
            svg, "text", {"x": str(50 + 130 * index), "y": "390"}
        ).text = tick_label
    ET.SubElement(svg, "text", {"x": "15", "y": "52"}).text = label
    for index, rule in enumerate(
        ("fixed_count", "fixed_area_poisson", "first_detection_or_cap")
    ):
        points = [
            (60 + 130 * j, 370 - 300 * row[metric] / maximum)
            for j, row in enumerate(r for r in rows if r["rule"] == rule)
        ]
        ET.SubElement(
            svg,
            "polyline",
            {
                "points": " ".join(f"{x},{y:.3f}" for x, y in points),
                "fill": "none",
                "stroke": ("#2266aa", "#b04c22", "#317249")[index],
                "stroke-dasharray": ("none", "6 3", "2 3")[index],
            },
        )
        ET.SubElement(
            svg,
            "text",
            {
                "x": "500",
                "y": str(50 + 24 * index),
                "fill": ("#2266aa", "#b04c22", "#317249")[index],
            },
        ).text = rule
    ET.SubElement(
        svg, "text", {"x": "60", "y": "405"}
    ).text = "Target fraction (categorical); 100-grain cap or expected area count"
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def publish(
    repository: Path, output: Path, product: dict[str, Any], command: list[str]
) -> dict[str, Any]:
    """Write private evidence; product must come from the authorized source owner."""
    root = repository.resolve(strict=True)
    try:
        destination = require_absent_artifact_output(
            root, output if output.is_absolute() else root / output
        )
    except ReportRebuildError as error:
        raise ValueError(
            "A new directory under repository artifacts is required"
        ) from error
    parent = destination.parent.stat(follow_symlinks=False)
    datasets, samples = build_inventory(product)
    model = [
        {"target_fraction": p, "count_cap": 100, "area_expected_count": 100, **result}
        for p in (0.001, 0.01, 0.05)
        for result in compare_stopping_rules(p, 100, 100)
    ]
    peers = {
        "dataset-protocols.csv": csv_bytes(datasets),
        "sample-protocol-status.csv": csv_bytes(samples),
        "controlled-stopping-rules.csv": csv_bytes(model),
        "detection.svg": _figure(model, metric="detection"),
        "estimator-bias.svg": _figure(model, metric="bias"),
    }
    receipt = {
        "schema": "swedish-counting-protocol-review.v1",
        "repository_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip(),
        "revision_scope": "repository_head_not_executing_code_or_clean_checkout_attestation",
        "producer_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "model_sha256": sha256(
            Path(__file__).with_name("stopping.py").read_bytes()
        ).hexdigest(),
        "inventory_sha256": sha256(
            Path(__file__).with_name("inventory.py").read_bytes()
        ).hexdigest(),
        "command": command,
        "source_snapshot_id": product["source_snapshot_id"],
        "register_sha256": product["register_sha256"],
        "retained_screen_sha256": product["retained_screen_sha256"],
        "source_inputs": product["source_inputs"],
        "source_use": product["source_use"],
        "dataset_count": len(datasets),
        "sample_count": len(samples),
        "dataset_countries": dict(
            sorted(Counter(row["country_code"] for row in datasets).items())
        ),
        "sample_countries": dict(
            sorted(Counter(row["country_code"] for row in samples).items())
        ),
        "scope": "private protocol inventory and controlled model; no empirical endpoint comparison or original counting effort established",
        "model": "independent constant target fraction; fixed count, Poisson area conditional on nonempty, or first detection capped at 100",
        "outputs_sha256": {
            name: sha256(data).hexdigest() for name, data in peers.items()
        },
    }
    peers["receipt.json"] = (
        json.dumps(receipt, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode()
    with OwnedTreeWriter(
        destination,
        max_bytes=sum(map(len, peers.values())),
        max_files=len(peers),
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        for name, data in peers.items():
            writer.write_bytes(name, data)
        writer.validate_publication_attachment(destination)
    return receipt


def main(argv: list[str] | None = None) -> int:
    """Run source-authorized accounting and publish a private protocol review."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "raw-root",
        "normalized-root",
        "register",
        "retained-screen",
        "policy",
        "capture-receipt",
        "public-responses",
        "historical-records",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--trusted-capture-sha256", required=True)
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
        purpose="swedish-counting-protocol-review",
    )
    receipt = publish(
        args.repository,
        args.output,
        product,
        [
            "python",
            "-m",
            "bijux_pollenomics_dev.source_completion.neotoma.counting_protocols.review",
            *(sys.argv[1:] if argv is None else argv),
        ],
    )
    print(
        json.dumps(
            {
                "dataset_count": receipt["dataset_count"],
                "sample_count": receipt["sample_count"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
