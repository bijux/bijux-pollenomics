"""Recheck the conditional ABB source-annulus and receiving-disk comparison."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra.dispersal.kernels import (
    dispersal_factor,
    lake_annulus_influx,
)
from bijux_pollenomics_lra.dispersal.receiver_annulus import circular_receiver_annulus
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)

HERE = Path(__file__).resolve().parent
PROTOCOL_SHA = "b71dd106ff5381adeb57eef87bbd8617da1262626c845e379d5b0afe70dbdf66"
RESULT_SHA = "fb31cd8d686af97d070daa4e5e15b511b9c4fede1a034cedebd1145f1aef613b"
CONSUMER_SHA = "cef23000ad9e87e6d9fe19262f01e5f334474e57513219baac6a5bed225fd466"
LIMITS_SHA = "1f7fdc5ab003598143146e09ab50c83940d3f0ef8095f3e39bb9a87c73117c28"
SOURCE_PRODUCT = "reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product"
N_INTERVALS = 200_000


def _read_bound(name: str, expected: str) -> dict[str, Any]:
    raw = (HERE / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Kernel comparison evidence changed: {name}")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError(f"Kernel comparison evidence must be an object: {name}")
    return value


def _survival(distance: Any, speed: float) -> Any:
    """Evaluate the direct neutral-GPM curve without the source LOESS fit."""
    return np.exp(
        -4 * speed * np.asarray(distance) ** 0.125 / (0.25 * 3 * np.sqrt(np.pi) * 0.12)
    )


class _DirectGPM:
    def __init__(self, speed: float) -> None:
        self.speed = speed

    def predict(self, distance: Any) -> Any:
        return _survival(distance, self.speed)


def _overlap(
    domain: float, distance: npt.NDArray[np.float64]
) -> npt.NDArray[np.float64]:
    """Fraction of a 98 m receiver disk inside a centered domain disk."""
    radius = 98.0
    result = np.empty_like(distance)
    inside = distance + radius <= domain
    outside = distance >= domain + radius
    result[inside] = 1.0
    result[outside] = 0.0
    partial = ~(inside | outside)
    separation = distance[partial]
    left = np.clip(
        (separation**2 + radius**2 - domain**2) / (2 * separation * radius), -1, 1
    )
    right = np.clip(
        (separation**2 + domain**2 - radius**2) / (2 * separation * domain), -1, 1
    )
    radicand = np.maximum(
        0,
        (-separation + radius + domain)
        * (separation + radius - domain)
        * (separation - radius + domain)
        * (separation + radius + domain),
    )
    result[partial] = (
        radius**2 * np.arccos(left)
        + domain**2 * np.arccos(right)
        - 0.5 * np.sqrt(radicand)
    ) / (np.pi * radius**2)
    return np.clip(result, 0, 1)


def _overlap_interval(speed: float) -> tuple[float, float]:
    """Bound the monotone overlap discretization, excluding floating-point error."""
    lower = upper = 0.0
    for left, right in ((0.0, 196.0), (196.0, 99902.0), (99902.0, 100098.0)):
        if left == 196.0:
            mass = float(_survival(left, speed) - _survival(right, speed))
            lower += mass
            upper += mass
            continue
        points = np.linspace(left, right, N_INTERVALS + 1)
        masses = _survival(points[:-1], speed) - _survival(points[1:], speed)
        inner = _overlap(98.0, points)
        outer = _overlap(100000.0, points)
        lower += float(np.dot(masses, np.maximum(0, outer[1:] - inner[:-1])))
        upper += float(np.dot(masses, np.minimum(1, outer[:-1] - inner[1:])))
    return lower, upper


def _cover(counts: list[int], ppes: list[float], factors: list[float]) -> list[float]:
    with localcontext() as context:
        context.prec = 50
        weights = [
            Decimal(count) / (Decimal(str(ppe)) * Decimal(str(factor)))
            for count, ppe, factor in zip(counts, ppes, factors, strict=True)
        ]
        return [float(100 * value / sum(weights)) for value in weights]


def verify(input_root: Path) -> dict[str, Any]:
    """Re-read the retained product and compare the two declared kernel channels."""
    protocol = _read_bound("protocol.json", PROTOCOL_SHA)
    saved = _read_bound("result.json", RESULT_SHA)
    consumer = _read_bound("consumer-check.json", CONSUMER_SHA)
    _read_bound("support-limits.json", LIMITS_SHA)
    if (
        saved["protocol_sha256"] != PROTOCOL_SHA
        or saved["source_manifest_sha256"] != protocol["source_manifest_sha256"]
        or consumer["audit_result_sha256"] != RESULT_SHA
    ):
        raise ValueError("Kernel comparison lineage differs")
    product = input_root / SOURCE_PRODUCT
    read_lra_product(
        product, expected_manifest_sha256=protocol["source_manifest_sha256"]
    )
    request = json.loads((product / "request.json").read_bytes())
    validate_request(request, input_root=input_root)
    sample = request["regional"]["samples"][0]
    if (
        request["taxa"] != protocol["taxa"]
        or sample["counts"] != protocol["counts"]
        or request["regional"]["basin"]["diameter_m"] != 196
        or [row["ppe"] for row in request["parameters"]] != protocol["ppe"]
        or [row["fallspeed_m_s"] for row in request["parameters"]]
        != protocol["fall_speed_m_s"]
    ):
        raise ValueError("Source product panel or support differs")
    with (product / "numerical/deposition_factors.csv").open(newline="") as stream:
        stored = {row["index"]: float(row["K"]) for row in csv.DictReader(stream)}
    if set(stored) != set(protocol["taxa"]):
        raise ValueError("Source product factor axis differs")
    rows = saved["rows"]
    if len(rows) != len(protocol["taxa"]):
        raise ValueError("Kernel comparison axis differs")
    source_values: list[float] = []
    direct_values: list[float] = []
    disk_values: list[float] = []
    for index, (name, speed) in enumerate(
        zip(protocol["taxa"], protocol["fall_speed_m_s"], strict=True)
    ):
        source = float(dispersal_factor(speed, "lake", 196, "gpm neutral", 100000, 3))
        steps = np.arange(2, 97, 2, dtype=float)
        direct_sum = 0.0
        for point in steps:
            # The source helper only uses the model's predict method; this
            # substitution deliberately bypasses its LOESS interpolation.
            direct_sum += lake_annulus_influx(
                point,
                196,
                _DirectGPM(speed),  # type: ignore[arg-type]
                2,
                100000,
            )
        direct = float(direct_sum / (np.pi * steps[-1] ** 2))
        disk = circular_receiver_annulus(
            receiver_radius_m=98,
            inner_radius_m=98,
            outer_radius_m=100000,
            fall_speed_m_s=speed,
            diffusion_coefficient=0.12,
            turbulence_parameter=0.25,
            wind_speed_m_s=3,
            absolute_tolerance=1e-10,
            relative_tolerance=1e-9,
            quadrature_limit=200,
        )
        low, high = _overlap_interval(speed)
        row = rows[index]
        if (
            row["taxon"] != name
            or abs(source - stored[name]) > 1e-14
            or abs(source - row["source_lake_loess"]) > 1e-13
            or abs(direct - row["source_lake_direct_gpm"]) > 1e-13
            or abs(disk.factor - row["disk_factor"]) > 1e-9
            or not low <= disk.factor <= high
            or abs(low - row["independent_overlap_lower"]) > 2e-8
            or abs(high - row["independent_overlap_upper"]) > 2e-8
            or abs(
                row["overlap_width"]
                - (row["independent_overlap_upper"] - row["independent_overlap_lower"])
            )
            > 1e-14
            or abs(row["interpolation_delta"] - (direct - source)) > 1e-13
            or abs(row["geometry_and_integration_delta"] - (disk.factor - direct))
            > 1e-9
        ):
            raise ValueError("Kernel factor or overlap check differs")
        source_values.append(source)
        direct_values.append(direct)
        disk_values.append(disk.factor)
    counts = protocol["counts"]
    ppes = protocol["ppe"]
    for key, factors in (
        ("source_cover_percent", source_values),
        ("direct_source_cover_percent", direct_values),
        ("disk_cover_percent", disk_values),
    ):
        if not np.allclose(
            _cover(counts, ppes, factors),
            [float(x) for x in saved[key]],
            rtol=0,
            atol=1e-9,
        ):
            raise ValueError("Kernel cover closure differs")
    disk_cover = fixed_site_cover_covariance(
        np.array([counts]),
        np.array([disk_values]),
        np.array(ppes),
        np.zeros((2, 2)),
        taxon_measured=np.ones((1, 2), dtype=bool),
    ).cover
    if not np.allclose(disk_cover, consumer["cover_fraction"], rtol=0, atol=1e-12):
        raise ValueError("Receiving-disk cover consumer differs")
    lower = _cover(
        counts,
        ppes,
        [rows[0]["independent_overlap_upper"], rows[1]["independent_overlap_lower"]],
    )[0]
    upper = _cover(
        counts,
        ppes,
        [rows[0]["independent_overlap_lower"], rows[1]["independent_overlap_upper"]],
    )[0]
    if not np.allclose(
        [lower, upper],
        [
            float(consumer["independent_overlap_betula_percent_lower"]),
            float(consumer["independent_overlap_betula_percent_upper"]),
        ],
        rtol=0,
        atol=1e-10,
    ):
        raise ValueError("Receiving-disk overlap interval differs")
    return {
        "taxa": protocol["taxa"],
        "source_percent": _cover(counts, ppes, source_values),
        "disk_percent": _cover(counts, ppes, disk_values),
        "status": "partial; combined support and numerical limitations remain",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.input_root), sort_keys=True))


if __name__ == "__main__":
    main()
