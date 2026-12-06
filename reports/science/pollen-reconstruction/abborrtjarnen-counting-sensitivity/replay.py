"""Verify the ABB fixed-total counting sensitivity against its retained reader inputs."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra.models.observation import PollenObservationDraws
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)
from bijux_pollenomics_lra.workflows.observation import sample_pollen_observations

HERE = Path(__file__).resolve().parent
PROTOCOL_SHA256 = "244f4484cb026193a3d284c0fded947b2301d196e649b180bde562400e30538f"
DRAWS_SHA256 = "51659d0ad825f18264c383699ceae60013d16dcb042d330dba48d57ecee1cd13"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _same_number(value: object, expected: float) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return False
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return False
    return math.isfinite(number) and math.isclose(
        number, expected, rel_tol=0, abs_tol=1e-15
    )


def _same_array(value: object, expected: np.ndarray) -> bool:
    try:
        raw = np.asarray(value)
        if raw.dtype.kind not in "iuf":
            return False
        actual = np.asarray(raw, dtype=float)
    except (TypeError, ValueError, OverflowError):
        return False
    return actual.shape == expected.shape and bool(
        np.isfinite(actual).all() and np.allclose(actual, expected, rtol=0, atol=1e-15)
    )


def verify(input_root: Path) -> dict[str, Any]:
    """Re-read and reproduce the frozen plug-in experiment without changing it."""
    if _digest(HERE / "protocol.json") != PROTOCOL_SHA256:
        raise ValueError("Counting protocol changed")
    protocol = json.loads((HERE / "protocol.json").read_bytes())
    source = HERE / protocol["source_product"]
    read_lra_product(
        source, expected_manifest_sha256=protocol["source_manifest_sha256"]
    )
    request = json.loads((source / "request.json").read_bytes())
    validate_request(request, input_root=input_root)
    sample = request["regional"]["samples"][0]
    taxa = protocol["taxa"]
    counts = protocol["pooled_counts"]
    if (
        request["taxa"] != taxa
        or sample["counts"] != counts
        or sample["native_source"]["sample_ids"] != protocol["sample_ids"]
        or sample["native_source"]["full_pollen_nisp"] != 2421
        or sum(counts) != protocol["effort"]
    ):
        raise ValueError("Native panel or denominator differs")
    fractions_path = HERE / "pollen-fractions.json"
    if _digest(fractions_path) != protocol["fraction_declaration_sha256"]:
        raise ValueError("Plug-in pollen fraction declaration changed")
    fractions = json.loads(fractions_path.read_bytes())
    if fractions != {name: counts[i] / sum(counts) for i, name in enumerate(taxa)}:
        raise ValueError("Plug-in fractions do not match native counts")
    with (source / "numerical/deposition_factors.csv").open(newline="") as stream:
        factors = {row["index"]: Decimal(row["K"]) for row in csv.DictReader(stream)}
    if set(factors) != set(taxa):
        raise ValueError("Deposition axis differs")
    ppes = [Decimal(str(row["ppe"])) for row in request["parameters"]]
    if [row["taxon"] for row in request["parameters"]] != taxa:
        raise ValueError("PPE axis differs")
    deposition = np.array([[float(factors[name]) for name in taxa]])
    ppe = np.array([float(value) for value in ppes])
    covariance = fixed_site_cover_covariance(
        np.array([counts]),
        deposition,
        ppe,
        np.zeros((2, 2)),
        taxon_measured=np.ones((1, 2), dtype=bool),
    )
    raw_draws = (HERE / "draws.json").read_text()
    saved = PollenObservationDraws(raw_draws, DRAWS_SHA256)
    saved.validate_predictive_intervals()
    source_sha = next(
        row["sha256"]
        for row in request["evidence"]
        if row["evidence_id"] == sample["raw_evidence_id"]
    )
    repeat = sample_pollen_observations(
        fractions,
        effort=protocol["effort"],
        repeats=protocol["repeats"],
        seed=protocol["seed"],
        coverage=protocol["coverage"],
        prediction_sha256=protocol["fraction_declaration_sha256"],
        effort_evidence_sha256=source_sha,
    )
    if repeat.canonical_result_json != raw_draws:
        raise ValueError("Seeded observation draws differ")
    payload = saved.as_dict()
    draws = np.asarray(payload["counts"])
    if draws.shape != (protocol["repeats"], 2) or not np.all(
        draws.sum(axis=1) == protocol["effort"]
    ):
        raise ValueError("Draw denominator differs")
    weights = 1 / (deposition[0] * ppe)
    cover = draws[:, 0] * weights[0] / (draws @ weights)
    mean = float(cover.mean())
    variance = float(cover.var(ddof=1))
    mean_se = math.sqrt(variance / len(cover))
    centered = cover - mean
    variance_se = math.sqrt(
        max(0.0, float(np.mean(centered**4)) - variance**2) / len(cover)
    )
    with localcontext() as context:
        context.prec = 70
        n = protocol["effort"]
        probability = Decimal.from_float(
            payload["declaration"]["effective_pollen_fraction"][taxa[0]]
        )
        complement = 1 - probability
        mass = complement**n
        total = first = second = Decimal(0)
        a = 1 / (ppes[0] * factors[taxa[0]])
        b = 1 / (ppes[1] * factors[taxa[1]])
        for value in range(n + 1):
            mapped = Decimal(value) * a / (Decimal(value) * a + Decimal(n - value) * b)
            total += mass
            first += mass * mapped
            second += mass * mapped * mapped
            if value < n:
                mass *= (
                    Decimal(n - value) / Decimal(value + 1) * probability / complement
                )
        exact_mean = first / total
        exact_variance = second / total - exact_mean**2
    if (
        abs(mean - float(exact_mean)) > 3 * mean_se
        or abs(variance - float(exact_variance)) > 3 * variance_se
        or np.linalg.eigvalsh(covariance.counting_covariance).min() < -1e-12
        or np.max(np.abs(covariance.counting_covariance.sum(axis=1))) > 1e-12
    ):
        raise ValueError("Counting sensitivity check failed")
    summary = json.loads((HERE / "summary.json").read_bytes())
    summary_fields = {
        "protocol_sha256",
        "observation_draws_sha256",
        "attempted",
        "valid",
        "failed",
        "input_panel_n",
        "cover_plugin",
        "counting_covariance",
        "ppe_covariance",
        "counting_covariance_eigenvalues",
        "counting_covariance_row_sums",
        "exact_nonlinear_mean",
        "exact_nonlinear_variance",
        "monte_carlo_mean",
        "monte_carlo_variance",
        "monte_carlo_mean_se",
        "monte_carlo_variance_se",
        "delta_vs_exact_variance",
        "small_control_n2_mean",
        "wrong_n1_mean",
        "scope",
    }
    numeric_fields = (
        "monte_carlo_mean",
        "monte_carlo_variance",
        "monte_carlo_mean_se",
        "monte_carlo_variance_se",
        "delta_vs_exact_variance",
    )
    # Two equal-probability draws with unequal response weights have a
    # different nonlinear mean from a wrongly substituted one-grain effort.
    small_mean = Fraction(1, 2) * Fraction(2, 3) + Fraction(1, 4)
    if (
        not isinstance(summary, dict)
        or set(summary) != summary_fields
        or summary["scope"]
        != "conditional fixed-total count sensitivity; not total uncertainty or vegetation validation"
        or any(
            type(summary[name]) is not int
            for name in ("attempted", "valid", "failed", "input_panel_n")
        )
        or any(type(summary[name]) not in (int, float) for name in numeric_fields)
        or any(
            not isinstance(summary[name], str)
            for name in ("exact_nonlinear_mean", "exact_nonlinear_variance")
        )
        or summary["protocol_sha256"] != PROTOCOL_SHA256
        or summary["observation_draws_sha256"] != DRAWS_SHA256
        or summary["attempted"] != len(draws)
        or summary["valid"] != len(cover)
        or summary["failed"] != 0
        or summary["input_panel_n"] != n
        or summary["small_control_n2_mean"] != str(small_mean)
        or summary["wrong_n1_mean"] != str(Fraction(1, 2))
        or small_mean == Fraction(1, 2)
        or not _same_number(summary["monte_carlo_mean"], mean)
        or not _same_number(summary["monte_carlo_variance"], variance)
        or not _same_number(summary["monte_carlo_mean_se"], mean_se)
        or not _same_number(summary["monte_carlo_variance_se"], variance_se)
        or not _same_number(summary["exact_nonlinear_mean"], float(exact_mean))
        or not _same_number(summary["exact_nonlinear_variance"], float(exact_variance))
        or not _same_number(
            summary["delta_vs_exact_variance"],
            float(covariance.counting_covariance[0, 0]) - float(exact_variance),
        )
        or not _same_array(summary["cover_plugin"], covariance.cover)
        or not _same_array(
            summary["counting_covariance"], covariance.counting_covariance
        )
        or not _same_array(summary["ppe_covariance"], covariance.ppe_covariance)
        or not _same_array(
            summary["counting_covariance_eigenvalues"],
            np.linalg.eigvalsh(covariance.counting_covariance),
        )
        or not _same_array(
            summary["counting_covariance_row_sums"],
            covariance.counting_covariance.sum(axis=1),
        )
    ):
        raise ValueError("Retained counting summary differs")
    return {"attempted": len(draws), "valid": len(cover), "failed": 0, "panel_n": n}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.input_root), sort_keys=True))


if __name__ == "__main__":
    main()
