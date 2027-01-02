"""Evaluate a declared finite PPE sensitivity at three-taxon box corners."""

from __future__ import annotations

from copy import deepcopy
import csv
from fractions import Fraction
from io import StringIO
from itertools import product
import json
from math import isfinite, lcm
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product

from . import ancient_three_taxon


def check_full_box(
    counts: list[int],
    factors: list[float],
    endpoints: list[tuple[float, float]],
    ranges: list[dict[str, str]],
    checker: Path,
) -> None:
    """Ask a trusted checker to bind each exact corner to a rational box bound."""
    if not (len(counts) == len(factors) == len(endpoints) == len(ranges) == 3):
        raise ValueError("PPE box checker requires three aligned axes")
    if any(type(n) is not int or n <= 0 for n in counts):
        raise ValueError("PPE box checker requires positive native counts")
    if any(not isfinite(k) or k <= 0 for k in factors):
        raise ValueError("PPE box checker requires positive deposition")
    if any(
        not isfinite(lo) or not isfinite(hi) or lo <= 0 or lo > hi
        for lo, hi in endpoints
    ):
        raise ValueError("PPE box checker requires ordered positive endpoints")
    if [row["taxon"] for row in ranges] != list(ancient_three_taxon.TAXA):
        raise ValueError("PPE box checker taxon axis differs")
    exact_factors = [Fraction.from_float(value) for value in factors]
    coefficients = [Fraction(n) / k for n, k in zip(counts, exact_factors, strict=True)]
    coeff_scale = lcm(*(value.denominator for value in coefficients))
    coeffs = [int(value * coeff_scale) for value in coefficients]
    bounds = [
        (Fraction.from_float(lo), Fraction.from_float(hi)) for lo, hi in endpoints
    ]
    scale = lcm(*(v.denominator for pair in bounds for v in pair))
    for i in range(3):
        order = (i, (i + 1) % 3, (i + 2) % 3)
        request: dict[str, Any] = {
            "a": coeffs[order[0]],
            "b": coeffs[order[1]],
            "c": coeffs[order[2]],
            "scale": scale,
        }
        for j, source in enumerate(order):
            request[f"lo{j}"] = int(bounds[source][0] * scale)
            request[f"hi{j}"] = int(bounds[source][1] * scale)
            for label, value in zip(("lower", "upper"), bounds[source], strict=True):
                request[f"{label}_{j}"] = {
                    "num": value.numerator,
                    "den": value.denominator,
                }
            request[("left", "middle", "right")[j]] = {
                "count": counts[source],
                "dep_num": exact_factors[source].numerator,
                "dep_den": exact_factors[source].denominator,
            }
        for label in ("minimum", "maximum"):
            value = Fraction(ranges[i][label])
            if value < 0:
                raise ValueError("PPE box checker requires nonnegative shares")
            request[label] = {"num": value.numerator, "den": value.denominator}
        checked = subprocess.run(
            [str(checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        if checked.returncode != 0 or checked.stdout != b"ppe-box-accepted\n":
            raise ValueError("PPE box checker refused the bound")


def classify_ppe_boxes(
    requests: list[dict[str, Any]], checker: Path
) -> tuple[bool, ...]:
    """Check each represented box independently with a distinct batch receipt."""
    if not requests or len(requests) > 256:
        raise ValueError("PPE box batch must contain between one and 256 requests")
    checked = subprocess.run(
        [str(checker)],
        input=json.dumps(requests).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if checked.returncode != 0:
        raise ValueError("PPE box classification checker refused the batch")

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("PPE box classification has duplicate fields")
            result[key] = value
        return result

    try:
        receipt = json.loads(checked.stdout, object_pairs_hook=unique)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("PPE box classification receipt is invalid") from error
    if (
        type(receipt) is not dict
        or set(receipt) != {"kind", "verdicts"}
        or receipt["kind"] != "ppe-box-verdicts"
        or type(receipt["verdicts"]) is not list
        or len(receipt["verdicts"]) != len(requests)
        or any(type(value) is not bool for value in receipt["verdicts"])
    ):
        raise ValueError("PPE box classification receipt differs from the batch")
    return tuple(receipt["verdicts"])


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
    bound_checker: Path | None = None,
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
        actual_request = json.loads((path / "request.json").read_text(encoding="utf-8"))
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
    result = {
        "taxa": list(ancient_three_taxon.TAXA),
        "counts": baseline["counts"],
        "source_nominal_ppe": [r["ppe"] for r in base["parameters"]],
        "source_ppe_sd": [r["ppe_sd"] for r in base["parameters"]],
        "corners": corners,
        "corner_ranges": ranges,
        "scope": "Eight represented-input corners of a chosen nominal plus/minus reported SD box with fixed counts, deposition and basin. Marginal corner ranges are not a probability, confidence interval, joint composition, ecological validation or a certified global bound.",
    }
    if bound_checker is not None:
        factor_rows = list(csv.DictReader(StringIO(factor_bytes.decode("utf-8"))))
        if [row["index"] for row in factor_rows] != list(ancient_three_taxon.TAXA):
            raise ValueError("PPE box checker deposition axis differs")
        factors = [float(row["K"]) for row in factor_rows]
        profiles = corner_profiles(base)
        endpoints = list(zip(profiles[0][1], profiles[-1][1], strict=True))
        check_full_box(baseline["counts"], factors, endpoints, ranges, bound_checker)
        read_lra_product(
            base_path, expected_manifest_sha256=baseline["manifest_sha256"]
        )
        if (base_path / factor_path).read_bytes() != factor_bytes:
            raise ValueError("PPE sensitivity baseline deposition changed")
        for row in corners:
            path = output / row["product"]
            read_lra_product(path, expected_manifest_sha256=row["manifest_sha256"])
            if (path / factor_path).read_bytes() != factor_bytes:
                raise ValueError("PPE sensitivity deposition changed")
        result["scope"] = (
            "Eight represented-input corners of a chosen nominal plus/minus reported SD box with fixed counts, deposition and basin. Marginal ranges are not a probability, confidence interval, joint composition, ecological validation or a bound on host floating-point error."
        )
        result["rational_box_checker"] = {
            "status": "caller-supplied-checker-accepted",
            "scope": "The trusted checker binds each emitted exact corner share and bounds the exact inverse-weight law over the positive rational PPE box. It does not authenticate source parsing or the checker, bound host float error, establish a probability or jointly attain all marginal endpoints.",
        }
    return result
