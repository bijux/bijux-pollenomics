"""Read a pinned current diagnostic without promoting it to a cover estimate."""

from __future__ import annotations

import csv
import hashlib
from io import StringIO
import json
import math
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import (
    read_regular_file,
    validate_regular_namespace,
)


def read_report(root: Path, *, expected_manifest_sha256: str) -> dict[str, Any]:
    """Authenticate all three peers and recompute represented numeric summaries."""
    root = root.absolute()
    validate_regular_namespace(
        root,
        {"manifest.json", "report.json", "ring-cover.csv"},
        max_files=3,
        max_bytes=4 * 1024 * 1024,
    )
    raw = read_regular_file(root / "manifest.json", max_bytes=65536)
    if hashlib.sha256(raw).hexdigest() != expected_manifest_sha256:
        raise ValueError("Analytical report manifest differs from its external pin")
    manifest = json.loads(raw)
    members = {
        name: read_regular_file(root / name, max_bytes=2 * 1024 * 1024)
        for name in ("report.json", "ring-cover.csv")
    }
    if manifest != {
        "schema_version": "analytical-love-report-manifest.v1",
        "members": {
            name: hashlib.sha256(value).hexdigest() for name, value in members.items()
        },
    }:
        raise ValueError("Analytical report peer identity differs")
    report = json.loads(members["report.json"])
    if (
        report.get("schema_version") != "analytical-love-executed-report.v1"
        or report.get("status") != "computed_diagnostic_not_validated_cover"
        or json.dumps(report.get("protocol"), sort_keys=True, allow_nan=False)
        != json.dumps(
            {"rings": 10, "repeats": 2, "stochastic": False, "error": False},
            sort_keys=True,
        )
    ):
        raise ValueError("Unsupported diagnostic qualification")
    rows = list(csv.DictReader(StringIO(members["ring-cover.csv"].decode("utf-8"))))
    groups: dict[int, list[dict[str, str]]] = {}
    for row in rows:
        groups.setdefault(int(row["ring"]), []).append(row)
    if (
        len(rows) != 100
        or set(groups) != set(range(1, 11))
        or any(
            len(group) != 10 or len({r["taxon"] for r in group}) != 10
            for group in groups.values()
        )
    ):
        raise ValueError("Diagnostic taxon/ring population differs")
    axis = [r["taxon"] for r in groups[1]]
    valid: list[float] = []
    coordinates = []
    for ring, group in sorted(groups.items()):
        if [r["taxon"] for r in group] != axis:
            raise ValueError("Diagnostic taxon axes differ")
        if any(row["valid"] != ("true" if ring >= 8 else "false") for row in group):
            raise ValueError("Diagnostic strict basin mask differs")
        if ring < 8:
            if any(row["cover_fraction"] for row in group):
                raise ValueError("Excluded ring contains an estimate")
        else:
            values = [float(row["cover_fraction"]) for row in group]
            if not all(math.isfinite(value) for value in values):
                raise ValueError("Admitted diagnostic cells must be finite")
            valid.extend(values)
            coordinates.append(float(group[0]["mean_radius"]))
    expected = {
        "ring_count": 10,
        "valid_ring_count": 3,
        "valid_mean_radii": coordinates,
        "taxon_count": 10,
        "negative_cells": sum(v < 0 for v in valid),
        "above_one_cells": sum(v > 1 for v in valid),
        "min_cover_fraction": min(valid),
        "max_cover_fraction": max(valid),
        "largest_taxon_ring_span": max(
            max(valid[k::10]) - min(valid[k::10]) for k in range(10)
        ),
        "ring_cover_sha256": hashlib.sha256(members["ring-cover.csv"]).hexdigest(),
    }
    for key, value in expected.items():
        if type(report.get(key)) is not type(value) or report[key] != value:
            raise ValueError("Diagnostic summary differs from represented rows: " + key)
    return dict(report)
