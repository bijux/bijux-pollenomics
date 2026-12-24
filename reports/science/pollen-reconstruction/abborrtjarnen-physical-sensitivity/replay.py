"""Replay conditional ABB disk-radius and wind scenarios against retained evidence."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from bijux_pollenomics.analysis.lra.inputs.lock_custody import (
    validate_historical_request,
)
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra.dispersal.receiver_annulus import circular_receiver_annulus
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)

ARCHIVED_LOCK = Path(
    "data/provenance/dependency-locks/"
    "df9f96846a7704316cae120968e0346451f4e33797e5a01ff0c01536a213472b/uv.lock"
)
HERE = Path(__file__).resolve().parent
BOUND = {
    "protocol.json": "0b46b07dace86f11a1e50c7b624ae6aed8236b30cbe6bd60d084768e7c84bdf1",
    "result.json": "b2c5c8ba5ea00e1abf86de29ced6bb2cbc0d1dc36423f668b28340e084d1e281",
    "historical-comparison-protocol.json": "68aee459133bea13e6eafe06d6664e7dd7560a7bedef8deae0ecbca279c6a4d0",
    "historical-comparison.json": "1c84bc8685786754e5c47a5dfe7f8da1027a81b87c5a818fda91c209c4ab064d",
}
HISTORICAL = (
    "docs/report/pollen-reconstruction/swedish-static-basin-scenarios/report.json"
)
SOURCE = "reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product"


def bound(path: Path, expected: str) -> dict[str, Any]:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Evidence identity mismatch: {path}")
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError(f"Expected an object: {path}")
    return value


def replay(root: Path) -> None:
    protocol, result, comparison_protocol, comparison = (
        bound(HERE / name, digest) for name, digest in BOUND.items()
    )
    source = root / SOURCE
    read_lra_product(
        source, expected_manifest_sha256=protocol["source_manifest_sha256"]
    )
    request = json.loads((source / "request.json").read_bytes())
    validate_historical_request(
        request,
        input_root=root,
        archived_lock=ARCHIVED_LOCK,
    )
    sample = request["regional"]["samples"][0]
    if (
        request["taxa"] != protocol["taxa"]
        or sample["counts"] != protocol["counts"]
        or sample["native_source"]["full_pollen_nisp"]
        != protocol["full_reported_pollen_nisp"]
        or [x["ppe"] for x in request["parameters"]] != protocol["ppe_point"]
        or [x["fallspeed_m_s"] for x in request["parameters"]]
        != protocol["fall_speed_m_s"]
    ):
        raise ValueError("Source product does not match the scenario protocol")
    with (root / "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv").open(
        newline=""
    ) as handle:
        table = list(csv.DictReader(handle))
    for parameter in request["parameters"]:
        matches = [
            row
            for row in table
            if row["Plant taxa/Pollen-morphological types"] == parameter["taxon"]
        ]
        if len(matches) != 1:
            raise ValueError("Parameter source taxon is not unique")
        mean, sd = matches[0]["PPE (SD)"].split(" (", 1)
        if (
            Decimal(str(parameter["ppe"])) != Decimal(mean)
            or Decimal(str(parameter["ppe_sd"])) != Decimal(sd.removesuffix(")"))
            or Decimal(str(parameter["fallspeed_m_s"]))
            != Decimal(matches[0]["FSP (m/s)"])
        ):
            raise ValueError("Parameter source values differ")
    rows = {(x["radius_m"], x["wind_m_s"]): x for x in result["rows"]}
    if (
        len(rows) != 9
        or result["attempted"] != 9
        or result["valid"] != 9
        or result["refused"] != 0
    ):
        raise ValueError("Scenario inventory changed")
    for radius in protocol["radii_m"]:
        for wind in protocol["wind_m_s"]:
            row = rows[radius, wind]
            response = [
                circular_receiver_annulus(
                    receiver_radius_m=radius,
                    inner_radius_m=radius,
                    outer_radius_m=protocol["land_outer_radius_m"],
                    fall_speed_m_s=speed,
                    diffusion_coefficient=protocol["diffusion_coefficient"],
                    turbulence_parameter=protocol["turbulence_parameter"],
                    wind_speed_m_s=wind,
                    absolute_tolerance=1e-10,
                    relative_tolerance=1e-9,
                    quadrature_limit=200,
                ).factor
                for speed in protocol["fall_speed_m_s"]
            ]
            output = fixed_site_cover_covariance(
                np.array([protocol["counts"]]),
                np.array([response]),
                np.array(protocol["ppe_point"]),
                np.zeros((2, 2)),
                taxon_measured=np.ones((1, 2), dtype=bool),
            )
            for actual, expected in (
                (response, row["k"]),
                (output.cover, row["cover_fraction"]),
                (output.counting_covariance, row["counting_covariance"]),
                (output.ppe_covariance, row["ppe_covariance_zero_control"]),
            ):
                if not np.allclose(actual, expected, rtol=0, atol=1e-10):
                    raise ValueError(f"Scenario mismatch: {radius} m, {wind} m/s")
    for row in rows.values():
        with localcontext() as context:
            context.prec = 50
            n0, n1 = map(Decimal, protocol["counts"])
            a = 1 / (Decimal(str(protocol["ppe_point"][0])) * Decimal(str(row["k"][0])))
            b = 1 / (Decimal(str(protocol["ppe_point"][1])) * Decimal(str(row["k"][1])))
            denominator = n0 * a + n1 * b
            gradient = [a * b * n1 / denominator**2, -a * b * n0 / denominator**2]
            finite = []
            for i, count in enumerate((n0, n1)):
                h = count * Decimal(str(protocol["finite_difference_relative_step"]))
                if i == 0:
                    plus = (n0 + h) * a / ((n0 + h) * a + n1 * b)
                    minus = (n0 - h) * a / ((n0 - h) * a + n1 * b)
                else:
                    plus = n0 * a / (n0 * a + (n1 + h) * b)
                    minus = n0 * a / (n0 * a + (n1 - h) * b)
                finite.append((plus - minus) / (2 * h))
            gap = max(abs(float(finite[i] - gradient[i])) for i in range(2))
        delta = 100 * (row["cover_fraction"][0] - rows[98, 3]["cover_fraction"][0])
        if (
            not np.allclose(
                [float(x) for x in gradient],
                [float(x) for x in row["gradient"]],
                rtol=0,
                atol=1e-15,
            )
            or not np.allclose(
                [float(x) for x in finite],
                [float(x) for x in row["finite_difference_gradient"]],
                rtol=0,
                atol=1e-15,
            )
            or abs(gap - row["maximum_gradient_difference"]) > 1e-20
            or gap > protocol["gradient_absolute_tolerance"]
            or abs(delta - row["betula_delta_percentage_points"]) > 1e-10
        ):
            raise ValueError("Scenario derived field mismatch")
    historic = bound(root / HISTORICAL, comparison_protocol["historical_report_sha256"])
    old = historic["cores"][0]["results"]
    profiles = {
        "metadata_radius_wind_3": (98, 3),
        "half_metadata_radius_wind_3": (49, 3),
        "double_metadata_radius_wind_3": (196, 3),
        "metadata_radius_wind_2": (98, 2),
        "metadata_radius_wind_4": (98, 4),
    }
    found = 0
    comparisons = {item["profile"]: item for item in comparison["comparisons"]}
    if set(comparisons) != set(profiles):
        raise ValueError("Historical comparison inventory changed")
    for item in old:
        if (
            item["profile"] not in profiles
            or item["younger_cal_bp"] != 0
            or item["older_cal_bp_exclusive"] != 100
        ):
            continue
        row = rows[profiles[item["profile"]]]
        if (
            item["counts"] != [[578, 1131]]
            or item["panel_count_denominator"] != 1709
            or item["reported_all_pollen_NISP_sum"] != 2421
            or not np.allclose(item["cover"], row["cover_fraction"], rtol=0, atol=1e-10)
            or not np.allclose(
                item["counting_covariance"],
                row["counting_covariance"],
                rtol=0,
                atol=1e-10,
            )
        ):
            raise ValueError("Historical one-factor comparison differs")
        observed = comparisons[item["profile"]]
        cover_gap = float(
            np.max(
                np.abs(np.asarray(item["cover"]) - np.asarray(row["cover_fraction"]))
            )
        )
        covariance_gap = float(
            np.max(
                np.abs(
                    np.asarray(item["counting_covariance"])
                    - np.asarray(row["counting_covariance"])
                )
            )
        )
        if (
            abs(cover_gap - observed["max_cover_difference"]) > 1e-14
            or abs(covariance_gap - observed["max_counting_covariance_difference"])
            > 1e-18
        ):
            raise ValueError("Historical comparison gap differs")
        found += 1
    if found != 5:
        raise ValueError("Historical comparison inventory changed")
    for item in comparison["interactions"]:
        radius, wind = item["radius_m"], item["wind_m_s"]

        def cover(r: int, w: int) -> float:
            return float(100 * rows[r, w]["cover_fraction"][0])

        interaction = (
            cover(radius, wind) - cover(radius, 3) - cover(98, wind) + cover(98, 3)
        )
        if abs(interaction - item["betula_interaction_percentage_points"]) > 1e-10:
            raise ValueError("Scenario interaction differs")
    print("Replayed 9 conditional scenarios; 5 historical one-factor cases agree.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    replay(parser.parse_args().input_root)
