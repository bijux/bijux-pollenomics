"""Source-bound three-taxon sensitivity for the Bökesjön pilot window."""

from __future__ import annotations

from copy import deepcopy
import csv
from fractions import Fraction
import json
from math import lcm
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product

from . import sample_contributions
from .taxa.native import audit_native_window

TAXA = ("Betula", "Fraxinus", "Ulmus")
TAXON_IDS = (29, 369, 310)
OWNERS = (552419, 552422, 552421)
PANEL_SCOPE = (
    "Conditional point-age three-taxon panel at a declared static basin; not full "
    "vegetation, historical contributor membership, age uncertainty or independent "
    "validation."
)


def native_panel(repository: Path) -> list[list[int]]:
    """Read actual reported counts for all three taxa and source owners."""
    filename, size, digest, dataset, unit, chronology = sample_contributions.SOURCES[
        "BOKE"
    ]
    path = repository / "data/neotoma/raw/neotoma_pollen_dataset_downloads" / filename
    raw = sample_contributions._pinned_bytes(path, size, digest)
    native = audit_native_window(
        json.loads(raw),
        dataset_id=dataset,
        collection_unit_id=unit,
        chronology_id=chronology,
        window=sample_contributions.WINDOW,
    )
    if (
        native["site_id"] != 28872
        or native["unassignable_age_sample_ids"]
        or native["selected_sample_ids"] != list(OWNERS)
    ):
        raise ValueError("Ancient panel source identity or owner support differs")
    columns = []
    for label, taxon_id in zip(TAXA, TAXON_IDS, strict=True):
        rows = [
            row
            for row in native["taxon_axis"]
            if row["taxon_id"] == taxon_id and row["native_label"] == label
        ]
        if len(rows) != 1:
            raise ValueError("Ancient panel taxon identity differs")
        cells = rows[0]["cells"]
        if [cell["sample_id"] for cell in cells] != list(OWNERS) or any(
            cell["state"] != "reported_positive"
            or type(cell["count"]) is not int
            or cell["count"] <= 0
            for cell in cells
        ):
            raise ValueError(
                "Ancient panel requires reported positive counts for every owner"
            )
        columns.append([cell["count"] for cell in cells])
    return [list(row) for row in zip(*columns, strict=True)]


def check_exact_panel(
    counts: list[int],
    ppe: list[float],
    factors: list[float],
    shares: list[Fraction],
    checker: Path,
) -> None:
    """Check represented-input weights and the exact shares with a trusted checker."""
    weights = [
        Fraction(count) / (Fraction.from_float(p) * Fraction.from_float(k))
        for count, p, k in zip(counts, ppe, factors, strict=True)
    ]
    scale = lcm(*(weight.denominator for weight in weights))
    integers = [int(weight * scale) for weight in weights]
    inputs = []
    for count, p, k in zip(counts, ppe, factors, strict=True):
        pp, kk = Fraction.from_float(p), Fraction.from_float(k)
        inputs.append(
            {
                "count": count,
                "ppe_num": pp.numerator,
                "ppe_den": pp.denominator,
                "dep_num": kk.numerator,
                "dep_den": kk.denominator,
            }
        )
    request = {
        "first": integers[0],
        "second": integers[1],
        "third": integers[2],
        "total": sum(integers),
        "left": inputs[0],
        "middle": inputs[1],
        "right": inputs[2],
    }
    request.update(
        {
            f"share_{i}": {"num": value.numerator, "den": value.denominator}
            for i, value in enumerate(shares)
        }
    )
    checked = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if checked.returncode != 0 or checked.stdout != b"three-taxon-accepted\n":
        raise ValueError("Three-taxon checker refused the exact panel")


def prepare_request(
    base: dict[str, Any],
    samples: list[dict[str, Any]],
    native: list[list[int]],
) -> dict[str, Any]:
    """Assemble the governed ancient panel request for the authenticated owners."""
    if len(native) != 3 or [row["sample_id"] for row in samples] != list(OWNERS):
        raise ValueError("Ancient panel owner axis differs")
    if any(
        [row[0], row[2]]
        != [sample["panel_counts"]["Betula"], sample["panel_counts"]["Ulmus"]]
        for row, sample in zip(native, samples, strict=True)
    ):
        raise ValueError("Ancient panel differs from existing source account")
    counts = [sum(row[index] for row in native) for index in range(3)]
    full = sum(sample["pollen_N"] for sample in samples)
    if sum(counts) > full:
        raise ValueError("Ancient panel exceeds reported pollen denominator")
    request = deepcopy(base)
    request["taxa"] = list(TAXA)
    if [row["taxon"] for row in request["parameters"]] != list(TAXA):
        raise ValueError("Ancient panel parameter axis differs")
    sample = request["regional"]["samples"][0]
    sample.update(
        {
            "age_points_bp": [row["age_cal_bp"] for row in samples],
            "bin_id": "ancient-three-taxon",
            "coordinate": 2700,
            "counts": counts,
            "sample_id": "boke-54001-ancient-three-taxon",
        }
    )
    sample["native_source"].update(
        {
            "sample_ids": list(OWNERS),
            "full_pollen_nisp": full,
            "taxon_ids": list(TAXON_IDS),
        }
    )
    request["temporal_matching"]["bins"] = [
        {"bin_id": "ancient-three-taxon", "younger_bp": 2700, "older_bp": 3200}
    ]
    return request


def compute(
    repository: Path,
    destination: Path,
    base: dict[str, Any],
    samples: list[dict[str, Any]],
    native: list[list[int]],
    checker: Path | None = None,
) -> dict[str, Any]:
    """Execute and reopen the host REVEALS product for the reported panel."""
    request = prepare_request(base, samples, native)
    sample = request["regional"]["samples"][0]
    counts = sample["counts"]
    full = sample["native_source"]["full_pollen_nisp"]
    product = run_lra_request(request, input_root=repository, destination=destination)
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    with (destination / "numerical/reconstruction.csv").open(newline="") as stream:
        reconstruction = list(csv.DictReader(stream))
    with (destination / "numerical/deposition_factors.csv").open(newline="") as stream:
        deposition = list(csv.DictReader(stream))
    if len(reconstruction) != 1 or [row["index"] for row in deposition] != list(TAXA):
        raise ValueError("Ancient panel host axis differs")
    factors = [float(row["K"]) for row in deposition]
    ppe = [float(row["ppe"]) for row in request["parameters"]]
    weights = [
        Fraction(counts[i])
        / (Fraction.from_float(factors[i]) * Fraction.from_float(ppe[i]))
        for i in range(3)
    ]
    total = sum(weights, Fraction())
    exact = [100 * weight / total for weight in weights]
    if checker is not None:
        read_lra_product(
            product.directory,
            expected_manifest_sha256=product.manifest_sha256,
            normalization_source_root=repository,
            three_taxon_normalization_checker=checker,
        )
    reported = [float(reconstruction[0][f"{taxon}.mean"]) for taxon in TAXA]
    if any(
        abs(Fraction.from_float(value) - expected)
        > Fraction(1, 2000) + Fraction(1, 10**10)
        for value, expected in zip(reported, exact, strict=True)
    ):
        raise ValueError("Ancient panel host result differs from exact reference")
    return {
        "taxa": list(TAXA),
        "sample_ids": list(OWNERS),
        "counts": counts,
        "panel_nisp": sum(counts),
        "full_pollen_nisp": full,
        "outside_panel_nisp": full - sum(counts),
        "host_percent": reported,
        "exact_percent": [str(value) for value in exact],
        "betula_percent_within_betula_ulmus": str(
            100 * weights[0] / (weights[0] + weights[2])
        ),
        "manifest_sha256": product.manifest_sha256,
        "scope": PANEL_SCOPE,
    }
