"""Bound a conditional BUS two-taxon result under hypothetical inflow counts."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
from typing import Any

PRODUCT = Path("reports/science/pollen-reconstruction/bussjosjon-point-reveals/product")
MANIFEST_SHA256 = "f0dc74089d56975832fab3bdefa1b6e943f3b6c547d02052f06541e0c514b848"
TAXA = ("Betula", "Ulmus")


@dataclass(frozen=True, slots=True)
class Panel:
    """Exact represented counts and positive fixed response factors."""

    counts: tuple[int, int]
    response: tuple[Fraction, Fraction]


def _json(body: bytes) -> dict[str, Any]:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate source JSON field")
            result[key] = value
        return result

    value = json.loads(body, parse_float=Decimal, object_pairs_hook=pairs)
    if not isinstance(value, dict):
        raise ValueError("Source JSON object required")
    return value


def _read(root: Path, relative: Path, digest: str) -> bytes:
    path = root / relative
    if path.is_symlink() or not path.is_file() or path.resolve() != path:
        raise ValueError("A confined regular product file is required")
    body = path.read_bytes()
    if hashlib.sha256(body).hexdigest() != digest:
        raise ValueError(f"Product identity differs: {relative}")
    return body


def read_panel(repository: Path) -> Panel:
    """Read the pinned request and numerical factors from their shared manifest."""
    root = repository.resolve()
    manifest = _json(_read(root, PRODUCT / "manifest.json", MANIFEST_SHA256))
    files = manifest["files"]
    if not isinstance(files, dict):
        raise ValueError("Product file identities are required")
    requested = (
        "request.json",
        "numerical/deposition_factors.csv",
        "numerical/reconstruction.csv",
    )
    bodies = {name: _read(root, PRODUCT / name, files[name]) for name in requested}
    request = _json(bodies["request.json"])
    regional = request["regional"]
    samples = regional["samples"]
    if (
        len(samples) != 1
        or manifest["operation"] != "reveals"
        or manifest["data_kind"] != "source_observations"
    ):
        raise ValueError("One retained observed-pollen REVEALS panel is required")
    sample = samples[0]
    owner = sample["native_source"]
    if (
        owner["dataset_id"],
        owner["collection_unit_id"],
        owner["chronology_id"],
        sample["site_id"],
        sample["bin_id"],
    ) != (53995, 39238, 38418, "28869", "0-100"):
        raise ValueError("Retained core, chronology or bin identity differs")
    if (
        owner["sample_ids"] != [552110, 552109]
        or owner["taxon_ids"] != [29, 310]
        or owner["full_pollen_nisp"] != 1838
        or sample["age_type"] != "calibrated_bp"
        or sample["age_bounds_status"] != "not_reported"
        or sample["age_points_bp"] != [Decimal("14.4"), Decimal("54.2")]
    ):
        raise ValueError("Retained panel ownership, chronology or denominator differs")
    values = sample["counts"]
    if (
        len(values) != 2
        or any(type(n) is not int or n < 0 for n in values)
        or sum(values) <= 0
    ):
        raise ValueError("Two nonnegative integer panel counts are required")
    parameters = request["parameters"]
    if [row["taxon"] for row in parameters] != list(TAXA):
        raise ValueError("Request taxon order differs")
    factors = list(
        csv.DictReader(io.StringIO(bodies["numerical/deposition_factors.csv"].decode()))
    )
    if len(factors) != 2 or [row["index"] for row in factors] != list(TAXA):
        raise ValueError("Deposition factor taxon order differs")
    response = tuple(
        Fraction(str(row["ppe"])) * Fraction(factor["K"])
        for row, factor in zip(parameters, factors, strict=True)
    )
    if any(x <= 0 for x in response):
        raise ValueError("Positive fixed responses are required")
    panel = Panel((values[0], values[1]), (response[0], response[1]))
    rows = list(
        csv.DictReader(io.StringIO(bodies["numerical/reconstruction.csv"].decode()))
    )
    if len(rows) != 1 or abs(
        share(panel, (0, 0)) * 100 - Fraction(rows[0]["Betula.mean"])
    ) > Fraction(1, 200):
        raise ValueError("Saved rounded result differs from represented panel")
    return panel


def share(panel: Panel, removed: tuple[int, int]) -> Fraction:
    """Calculate the Betula share after an explicitly hypothetical subtraction."""
    if len(removed) != 2 or any(type(v) is not int or v < 0 for v in removed):
        raise ValueError("Removal must contain two nonnegative integers")
    if any(n > p for n, p in zip(removed, panel.counts, strict=True)):
        raise ValueError("Removal exceeds the observed panel")
    if any(type(v) is not int or v < 0 for v in panel.counts) or any(
        v <= 0 for v in panel.response
    ):
        raise ValueError("Valid panel counts and positive responses are required")
    b, u = (
        Fraction(n - r, 1) / k
        for n, r, k in zip(panel.counts, removed, panel.response, strict=True)
    )
    if b + u == 0:
        raise ValueError("Removal leaves no positive panel mass")
    return b / (b + u)


def assess(panel: Panel) -> dict[str, Any]:
    """Enumerate all allowed integer removals and named comparative controls."""
    b, u = panel.counts
    if b < 2 or u < 2 or b % 2 or u % 2:
        raise ValueError(
            "An even, positive two-taxon panel is required for the half-proportional control"
        )
    baseline = share(panel, (0, 0))
    if baseline <= Fraction(1, 2):
        raise ValueError("The retained baseline must favor Betula")
    crossing = next(
        (
            r
            for r in range(b + 1)
            if b - r + u and share(panel, (r, 0)) < Fraction(1, 2)
        ),
        None,
    )
    if crossing is None or crossing == 0:
        raise ValueError("A strict Betula-only crossing is required")
    scenarios = {
        "none": (0, 0),
        "proportional_half": (b // 2, u // 2),
        "betula_before_crossing": (crossing - 1, 0),
        "betula_after_crossing": (crossing, 0),
        "ulmus_half": (0, u // 2),
    }
    values = {name: share(panel, removed) for name, removed in scenarios.items()}
    if (
        values["none"] != values["proportional_half"]
        or not values["betula_before_crossing"]
        >= Fraction(1, 2)
        > values["betula_after_crossing"]
    ):
        raise ValueError("Named scenario invariant differs")
    shares = [
        share(panel, (x, y))
        for x in range(b + 1)
        for y in range(u + 1)
        if (b - x) + (u - y) > 0
    ]
    return {
        "counts": list(panel.counts),
        "response": [str(v) for v in panel.response],
        "allowed_integer_removals": len(shares),
        "betula_share_lower": str(min(shares)),
        "betula_share_upper": str(max(shares)),
        "scenarios": {
            k: {"removed": list(scenarios[k]), "betula_share": str(v)}
            for k, v in values.items()
        },
        "strict_betula_only_crossing": crossing,
    }


def main() -> None:
    """Write one local, source-bound conditional sensitivity report."""
    import argparse

    from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
        require_absent_artifact_output,
    )

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repository = args.repository.resolve()
    output = require_absent_artifact_output(repository, args.output)
    result = assess(read_panel(repository))
    result["source_manifest_sha256"] = MANIFEST_SHA256
    result["interpretation"] = (
        "Hypothetical removal under fixed responses; physical linkage and water transport are not established."
    )
    output.mkdir()
    (output / "report.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    main()
