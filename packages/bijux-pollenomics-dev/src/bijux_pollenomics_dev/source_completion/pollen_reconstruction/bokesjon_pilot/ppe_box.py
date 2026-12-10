"""Evaluate a declared finite PPE sensitivity at three-taxon box corners."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
from math import isfinite
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product

from . import ancient_three_taxon


def corner_profiles(base: dict[str, Any]) -> list[tuple[tuple[str, ...], list[float]]]:
    """Construct represented binary64 nominal ± source-SD scenario corners."""
    parameters = base["parameters"]
    if [row["taxon"] for row in parameters] != list(ancient_three_taxon.TAXA):
        raise ValueError("PPE sensitivity source taxon axis differs")
    endpoints = []
    for row in parameters:
        nominal, spread = row["ppe"], row["ppe_sd"]
        if any(
            type(value) not in (int, float) or not isfinite(value)
            for value in (nominal, spread)
        ):
            raise ValueError("PPE sensitivity requires finite numeric source values")
        if nominal <= 0 or spread < 0 or nominal - spread <= 0:
            raise ValueError("PPE sensitivity requires positive lower endpoints")
        pair = (float(nominal) - float(spread), float(nominal) + float(spread))
        if not all(isfinite(value) and value > 0 for value in pair):
            raise ValueError("PPE sensitivity endpoints must be finite and positive")
        endpoints.append(pair)
    return [
        (
            tuple("minus" if index == 0 else "plus" for index in indices),
            [endpoints[i][index] for i, index in enumerate(indices)],
        )
        for indices in product((0, 1), repeat=3)
    ]


def compute(
    repository: Path,
    output: Path,
    base: dict[str, Any],
    samples: list[dict[str, Any]],
    native: list[list[int]],
    baseline: dict[str, Any],
    checker: Path | None = None,
) -> dict[str, Any]:
    """Reopen the actual host product at all eight declared PPE corners."""
    base_path = output / "three-taxon"
    factor_path = Path("numerical/deposition_factors.csv")
    factor_bytes = (base_path / factor_path).read_bytes()
    corners = []
    for directions, ppe in corner_profiles(base):
        scenario = deepcopy(base)
        for row, value in zip(scenario["parameters"], ppe, strict=True):
            row["ppe"] = value
        expected_parameters = deepcopy(scenario["parameters"])
        expected_basin = deepcopy(scenario["regional"]["basin"])
        expected_configuration = deepcopy(scenario["configuration"])
        relative = Path("ppe-corners") / "-".join(directions)
        path = output / relative
        result = ancient_three_taxon.compute(
            repository, path, scenario, samples, native, checker=checker
        )
        if (path / factor_path).read_bytes() != factor_bytes:
            raise ValueError("PPE sensitivity deposition factors differ")
        actual_request = json.loads((path / "request.json").read_text())
        if (
            [row["taxon"] for row in actual_request["parameters"]]
            != list(ancient_three_taxon.TAXA)
            or actual_request["parameters"] != expected_parameters
            or actual_request["regional"]["basin"] != expected_basin
            or actual_request["configuration"] != expected_configuration
            or result["counts"] != baseline["counts"]
            or result["sample_ids"] != baseline["sample_ids"]
        ):
            raise ValueError("PPE sensitivity host inputs or axes differ")
        corners.append(
            {
                "directions": list(directions),
                "ppe_binary64": [v.hex() for v in ppe],
                "product": relative.as_posix(),
                "manifest_sha256": result["manifest_sha256"],
                "host_percent": result["host_percent"],
                "exact_percent": result["exact_percent"],
            }
        )
    ranges = []
    for i, taxon in enumerate(ancient_three_taxon.TAXA):
        values = [Fraction(row["exact_percent"][i]) for row in corners]
        ranges.append(
            {"taxon": taxon, "minimum": str(min(values)), "maximum": str(max(values))}
        )
    read_lra_product(base_path, expected_manifest_sha256=baseline["manifest_sha256"])
    if (base_path / factor_path).read_bytes() != factor_bytes:
        raise ValueError("PPE sensitivity baseline deposition changed")
    for row in corners:
        path = output / row["product"]
        read_lra_product(path, expected_manifest_sha256=row["manifest_sha256"])
        if (path / factor_path).read_bytes() != factor_bytes:
            raise ValueError("PPE sensitivity deposition changed")
    return {
        "taxa": list(ancient_three_taxon.TAXA),
        "counts": baseline["counts"],
        "source_nominal_ppe": [r["ppe"] for r in base["parameters"]],
        "source_ppe_sd": [r["ppe_sd"] for r in base["parameters"]],
        "corners": corners,
        "corner_ranges": ranges,
        "scope": "Eight represented-input corners of a chosen nominal plus/minus reported SD box with fixed counts, deposition and basin. Marginal corner ranges are not a probability, confidence interval, joint composition, ecological validation or a certified global bound.",
    }
