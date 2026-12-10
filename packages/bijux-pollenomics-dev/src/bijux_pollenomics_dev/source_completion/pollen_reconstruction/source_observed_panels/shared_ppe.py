"""Compute a declared cross-result shared-PPE component for retained panels."""

from __future__ import annotations

from collections import Counter
import csv
from fractions import Fraction
import hashlib
import io
import json
from math import isfinite
from pathlib import Path
import re
from typing import Any

REPORT = "docs/report/pollen-reconstruction/swedish-observed-lake-panels/report.json"
DOMAIN = (
    "docs/report/pollen-reconstruction/swedish-observed-lake-panels/window-domain.json"
)
PARAMETERS = "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv"
PINS = {
    REPORT: "a68d112c80202cb2b97245434a2cfe01af8f8f71733141f54768c711388ff7c2",
    DOMAIN: "3e156285d7b75a387c520506a49ce6d5846abf9d0b146a4c9a6c382e5cd38000",
    PARAMETERS: "32eac151566b41c186745dd077fabcddde06f64f9a3a2056699e88dbabd76d4d",
}
TAXA = ("Betula", "Ulmus")
GRIDS = ("779", "830", "880")
EDGES = (
    0,
    100,
    350,
    700,
    1200,
    1700,
    2200,
    2700,
    3200,
    3700,
    4200,
    4700,
    5200,
    5700,
    6200,
    6700,
    7200,
    7700,
    8200,
    8700,
    9200,
    9700,
    10200,
    10700,
    11200,
    11700,
)


def _parameters(raw: bytes) -> list[tuple[float, float]]:
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    values = []
    for taxon in TAXA:
        selected = [
            row for row in rows if row["Plant taxa/Pollen-morphological types"] == taxon
        ]
        if len(selected) != 1:
            raise ValueError("Shared PPE source axis differs")
        match = re.fullmatch(
            r"(\d+(?:\.\d+)?) \((\d+(?:\.\d+)?)\)", selected[0]["PPE (SD)"]
        )
        if match is None:
            raise ValueError("Shared PPE source values differ")
        mean, sd = map(float, match.groups())
        if not isfinite(mean) or not isfinite(sd) or mean <= 0 or sd < 0:
            raise ValueError("Shared PPE source parameters are invalid")
        values.append((mean, sd))
    return values


def derive(
    report: dict[str, Any],
    domain: dict[str, Any],
    parameters: list[tuple[float, float]],
) -> dict[str, Any]:
    """Build exact Gram factors; callers supplying decoded data own its authenticity."""
    if report.get("schema_version") != "source-observed-pollen-panel-publication.v1":
        raise ValueError("Retained panel schema differs")
    assumptions = report["scientific_assumptions"]
    if assumptions["pooling_panel"] != list(TAXA) or assumptions[
        "age_window_edges_cal_bp"
    ] != list(EDGES):
        raise ValueError("Retained panel or window axes differ")
    if len(parameters) != 2 or any(
        not isfinite(mean) or not isfinite(sd) or mean <= 0 or sd < 0
        for mean, sd in parameters
    ):
        raise ValueError("Shared PPE parameter axis differs")
    source_panels = [
        panel
        for panel in assumptions["literal_panels"]
        if panel["literal_panel"] == list(TAXA)
    ]
    if len(source_panels) != 1:
        raise ValueError("Retained PPE panel identity differs")
    source_parameters = source_panels[0]["public_parameter_rows"]
    if any(
        (source_parameters[taxon]["PPE"], source_parameters[taxon]["PPE_SD"]) != value
        for taxon, value in zip(TAXA, parameters, strict=True)
    ):
        raise ValueError("Retained and public PPE parameters differ")
    expected = {(grid, index) for grid in GRIDS for index in range(25)}
    statuses = {}
    for row in domain["windows"]:
        key = (row["grid_id"], row["window_index"])
        if type(key[1]) is not int or key not in expected or key in statuses:
            raise ValueError("Retained disposition axis differs")
        classification = row["classification"]
        missing = row["missing_native_dataset_ids"]
        if (
            classification
            not in ("complete_membership", "partial_membership", "all_members_absent")
            or not isinstance(missing, list)
            or row["missing_units_filled_as_zero"] is not False
            or (classification == "complete_membership") != (len(missing) == 0)
        ):
            raise ValueError("Retained disposition semantics differ")
        statuses[key] = row
    counts = Counter(row["classification"] for row in statuses.values())
    if (
        set(statuses) != expected
        or counts
        != {
            "complete_membership": 45,
            "partial_membership": 27,
            "all_members_absent": 3,
        }
        or domain["declared_grid_windows"] != 75
        or domain["classification_counts"] != dict(counts)
    ):
        raise ValueError("Retained 75-window population differs")
    rows = {}
    for row in report["multisite_baseline_windows"]:
        key = (row["grid_id"], row["window_index"])
        if (
            type(key[1]) is not int
            or key not in expected
            or key in rows
            or statuses[key]["classification"] != "complete_membership"
        ):
            raise ValueError("Retained baseline result axis differs")
        if (
            row["younger_cal_bp"] != EDGES[key[1]]
            or row["older_cal_bp_exclusive"] != EDGES[key[1] + 1]
        ):
            raise ValueError("Retained baseline window support differs")
        cover = row["conditional_panel_cover"]
        se = row["conditional_standard_error"]
        if (
            not isinstance(cover, list)
            or len(cover) != 2
            or not isinstance(se, list)
            or len(se) != 2
            or any(type(v) not in (float, int) or not isfinite(v) for v in cover + se)
            or any(v < 0 or v > 1 for v in cover)
            or any(v < 0 for v in se)
            or abs(sum(cover) - 1) > 1e-12
        ):
            raise ValueError("Retained cover or uncertainty axis differs")
        source_counts = row["selected_panel_counts_by_dataset"]
        if (
            not isinstance(source_counts, dict)
            or len(source_counts) != row["distinct_native_units"]
            or not source_counts
            or any(
                not isinstance(dataset, str)
                or not dataset.isdecimal()
                or not isinstance(counts, list)
                or len(counts) != 2
                or any(type(count) is not int or count < 0 for count in counts)
                or sum(counts) == 0
                for dataset, counts in source_counts.items()
            )
        ):
            raise ValueError("Retained source count support differs")
        rows[key] = row
    if set(rows) != {
        key
        for key, value in statuses.items()
        if value["classification"] == "complete_membership"
    }:
        raise ValueError("Retained baseline result population differs")
    scale = sum(
        (Fraction.from_float(sd) / Fraction.from_float(mean)) ** 2
        for mean, sd in parameters
    )
    axes = []
    factors = []
    for key in sorted(rows):
        row = rows[key]
        q = Fraction.from_float(float(row["conditional_panel_cover"][0]))
        factor = q * (1 - q)
        variance = scale * factor**2
        if any(
            variance > Fraction.from_float(float(se)) ** 2 + Fraction(1, 10**12)
            for se in row["conditional_standard_error"]
        ):
            raise ValueError("Shared PPE diagonal exceeds retained total variance")
        axes.append(
            {
                "grid_id": key[0],
                "window_index": key[1],
                "younger_cal_bp": EDGES[key[1]],
                "older_cal_bp_exclusive": EDGES[key[1] + 1],
                "source_counts_by_dataset": row["selected_panel_counts_by_dataset"],
                "source_betula_cover_binary64": float(q).hex(),
            }
        )
        factors.append(str(factor))
    return {
        "schema": "swedish-shared-ppe-delta-component.v1",
        "assumption_id": "shared-diagonal-ppe-delta.v1",
        "taxa": list(TAXA),
        "assumption": "One shared PPE vector across these results; diagonal per-taxon covariance from reported SDs, with count/PPE cross terms excluded. Fixed first-order response and fixed modeled inputs.",
        "unit": "fraction_squared",
        "parameters_binary64": [
            {"taxon": taxon, "ppe": mean.hex(), "sd": sd.hex()}
            for taxon, (mean, sd) in zip(TAXA, parameters, strict=True)
        ],
        "classification_counts": dict(counts),
        "dispositions": [statuses[key] for key in sorted(statuses)],
        "result_axes": axes,
        "shared_ppe_scale": str(scale),
        "first_taxon_factors": factors,
        "representation": "Exact rational first-taxon block C[i,j] = scale * factors[i] * factors[j]; other taxon signs reverse on each axis.",
        "scope": "PPE-only delta-method scenario using retained represented binary64 covers; not count cross-covariance, joint chronology, full posterior, fresh transport or empirical validation. Complementary axis uses exact 1-q, not a claim about serialized binary64 closure.",
    }


def read(repository: Path) -> dict[str, Any]:
    """Read pinned retained accounts and return the declared covariance component."""
    repository = repository.resolve()
    before = {path: (repository / path).read_bytes() for path in PINS}
    if any(
        hashlib.sha256(data).hexdigest() != PINS[path] for path, data in before.items()
    ):
        raise ValueError("Shared PPE retained source identity differs")
    result = derive(
        json.loads(before[REPORT]),
        json.loads(before[DOMAIN]),
        _parameters(before[PARAMETERS]),
    )
    if any((repository / path).read_bytes() != data for path, data in before.items()):
        raise ValueError("Shared PPE retained source changed during calculation")
    result["source_sha256"] = dict(PINS)
    return result


def entry(
    result: dict[str, Any],
    first: int,
    second: int,
    *,
    first_taxon: str = "Betula",
    second_taxon: str = "Betula",
) -> Fraction:
    """Return one exact two-axis covariance from the compact representation."""
    factors = result["first_taxon_factors"]
    if first_taxon not in TAXA or second_taxon not in TAXA:
        raise ValueError("Shared PPE taxon axis differs")
    if (
        type(first) is not int
        or type(second) is not int
        or not 0 <= first < len(factors)
        or not 0 <= second < len(factors)
    ):
        raise ValueError("Shared PPE result index differs")
    value = (
        Fraction(result["shared_ppe_scale"])
        * Fraction(factors[first])
        * Fraction(factors[second])
    )
    return -value if (first_taxon == "Ulmus") != (second_taxon == "Ulmus") else value


def main() -> None:
    """Print the source-bound shared-PPE component as JSON."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(read(args.repository), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
