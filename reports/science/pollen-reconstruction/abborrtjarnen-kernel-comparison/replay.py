"""Recheck the conditional ABB source-annulus and receiving-disk comparison."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
from typing import Any

import numpy as np
import numpy.typing as npt

from bijux_pollenomics.analysis.lra.inputs.lock_custody import (
    validate_historical_request,
)
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra.dispersal.kernels import (
    dispersal_factor,
    lake_annulus_influx,
)
from bijux_pollenomics_lra.dispersal.receiver_annulus import circular_receiver_annulus
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)

ARCHIVED_LOCK = Path(
    "data/provenance/dependency-locks/"
    "df9f96846a7704316cae120968e0346451f4e33797e5a01ff0c01536a213472b/uv.lock"
)
HERE = Path(__file__).resolve().parent
PROTOCOL_SHA = "b71dd106ff5381adeb57eef87bbd8617da1262626c845e379d5b0afe70dbdf66"
RESULT_SHA = "fb31cd8d686af97d070daa4e5e15b511b9c4fede1a034cedebd1145f1aef613b"
CONSUMER_SHA = "cef23000ad9e87e6d9fe19262f01e5f334474e57513219baac6a5bed225fd466"
LIMITS_SHA = "1f7fdc5ab003598143146e09ab50c83940d3f0ef8095f3e39bb9a87c73117c28"
ENCLOSURE_PROTOCOL_SHA = (
    "d2d8f36635329bd67609019f719f8d80bffcbb5dc56817fd477bf78ab0e6977c"
)
ENCLOSURE_RESULT_SHA = (
    "a30b465ae28c726dcb4c53c33cf5153567bb421ba3959d0d17faa23d56f3b07f"
)
DISK_ENCLOSURE_PROTOCOL_SHA = (
    "5aacef20d5980256fbf984d907f998ed436d82b6951239ceda8828d5f0324246"
)
DISK_ENCLOSURE_RESULT_SHA = (
    "3cdda2a7dd41e9d63e5b555572229465fe75c50a535766577eb781b0a0f30029"
)
LOESS_B1_PROTOCOL_SHA = (
    "3ecdcb1fadaf048c39614dd19cadc84cedf78d75111b55703d9dc3b4583e74d0"
)
LOESS_B1_RESULT_SHA = "2223bb957e70cc126d52f54f95f2f75b51e20bae4150ff979cb79cfa990eb1da"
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


def _ball(value: object) -> tuple[Fraction, Fraction]:
    """Expand a recorded Arb display ball without narrowing its endpoints."""
    if not isinstance(value, str):
        raise ValueError("Invalid enclosure ball")
    match = re.fullmatch(
        r"\[([+-]?[0-9.]+(?:e[+-]?[0-9]+)?) \+/- ([0-9.]+(?:e[+-]?[0-9]+)?)\]", value
    )
    if match is None:
        raise ValueError("Invalid enclosure ball")
    center, radius = (Fraction(part) for part in match.groups())
    if radius < 0:
        raise ValueError("Invalid enclosure ball")
    return center - radius, center + radius


def _annulus_cover_bounds(
    taxa: list[str],
    counts: list[int],
    ppe: list[float],
    factor_bounds: dict[str, dict[str, str]],
) -> dict[str, dict[str, str]]:
    """Propagate positive factor intervals through the exact two-taxon B1 ratio."""
    if (
        len(taxa) != 2
        or len(set(taxa)) != 2
        or len(counts) != 2
        or len(ppe) != 2
        or any(type(value) is not int or value <= 0 for value in counts)
        or any(not np.isfinite(value) or value <= 0 for value in ppe)
        or set(factor_bounds) != set(taxa)
    ):
        raise ValueError("Invalid cover inputs or factor axis")
    intervals = [
        (Fraction(factor_bounds[name]["lower"]), Fraction(factor_bounds[name]["upper"]))
        for name in taxa
    ]
    if any(not (0 < lower <= upper) for lower, upper in intervals):
        raise ValueError("Invalid positive factor bounds")
    p1, p2 = (Fraction.from_float(float(value)) for value in ppe)

    def first_cover(k1: Fraction, k2: Fraction) -> Fraction:
        first = Fraction(counts[0]) / (p1 * k1)
        second = Fraction(counts[1]) / (p2 * k2)
        return 100 * first / (first + second)

    low = first_cover(intervals[0][1], intervals[1][0])
    high = first_cover(intervals[0][0], intervals[1][1])
    return {
        taxa[0]: {"lower": str(low), "upper": str(high)},
        taxa[1]: {"lower": str(100 - high), "upper": str(100 - low)},
    }


def _source_style_enclosure(
    protocol: dict[str, Any], rows: list[dict[str, Any]]
) -> dict[str, Any]:
    """Authenticate and consume the distinct ideal source-style interval witness."""
    declared = _read_bound("annulus-enclosure-protocol.json", ENCLOSURE_PROTOCOL_SHA)
    evidence = _read_bound("annulus-enclosure-result.json", ENCLOSURE_RESULT_SHA)
    script = HERE / "annulus_enclosure.py"
    if (
        declared["retained_protocol_sha256"] != PROTOCOL_SHA
        or declared["retained_result_sha256"] != RESULT_SHA
        or declared["basin_radius_m"] != 98
        or declared["receiver_radii_m"] != list(range(2, 98, 2))
        or declared["subdivisions_per_2m_bin"] != [1, 4, 16]
        or declared["required_factor_bracket_width_at_finest"]
        != "<=0.001 for each taxon or unresolved"
        or evidence["protocol_sha256"] != ENCLOSURE_PROTOCOL_SHA
        or evidence["script_sha256"] != hashlib.sha256(script.read_bytes()).hexdigest()
        or evidence["wheel_sha256"] != declared["wheel_sha256"]
        or evidence["precision_bits"] != 128
        or evidence["goal_met"] is not True
        or evidence["profile"]
        != "binary64-exact-input ideal direct GPM; no production rounding or disk-geometry guarantee"
        or set(evidence["cases"]) != set(protocol["taxa"])
    ):
        raise ValueError("Source-style enclosure identity or scope differs")
    for key, value in declared["inputs"].items():
        number = float(key)
        if (
            number.hex() != value["hex"]
            or list(number.as_integer_ratio()) != value["ratio"]
        ):
            raise ValueError("Source-style binary input differs")
    if (
        [float(x) for x in ("0.024", "0.031")] != protocol["fall_speed_m_s"]
        or float("0.12") != protocol["gpm_diffusion_coefficient"]
        or float("0.25") != protocol["gpm_turbulence_parameter"]
        or float("3.0") != protocol["wind_m_s"]
    ):
        raise ValueError("Source-style source parameters differ")
    bounds = {}
    for row in rows:
        name = row["taxon"]
        case = evidence["cases"][name]
        if set(case) != {"1", "4", "16"}:
            raise ValueError("Source-style subdivisions differ")
        intervals = []
        for division in ("1", "4", "16"):
            item = case[division]
            lower_ball = _ball(item["lower_ball"])
            upper_ball = _ball(item["upper_ball"])
            width_ball = _ball(item["width_upper_ball"])
            lower, upper = lower_ball[0], upper_ball[1]
            least_possible_width = upper_ball[0] - lower_ball[1]
            greatest_possible_width = upper_ball[1] - lower_ball[0]
            if (
                not (Fraction(0) <= lower < upper <= Fraction(1))
                or width_ball[1] < least_possible_width
                or width_ball[0] > greatest_possible_width
            ):
                raise ValueError("Source-style bounds or width differ")
            intervals.append((lower, upper))
        if not (
            intervals[0][0]
            < intervals[1][0]
            < intervals[2][0]
            < intervals[2][1]
            < intervals[1][1]
            < intervals[0][1]
        ):
            raise ValueError("Source-style nesting differs")
        midpoint = _ball(case["1"]["source_midpoint_ball"])
        if (
            case["16"]["width_goal_met"] is not True
            or intervals[2][1] - intervals[2][0] > Fraction(1, 1000)
            or midpoint[1] >= intervals[2][0]
            or abs(
                (midpoint[0] + midpoint[1]) / 2
                - Fraction(str(row["source_lake_direct_gpm"]))
            )
            > Fraction(1, 10**12)
        ):
            raise ValueError("Source-style comparison differs")
        bounds[name] = {"lower": str(intervals[2][0]), "upper": str(intervals[2][1])}
    return {
        "taxa": protocol["taxa"],
        "geometry": "source receiver annuli, normalized at 96 m",
        "factor_bounds": bounds,
        "ideal_cover_percent_bounds": _annulus_cover_bounds(
            protocol["taxa"], protocol["counts"], protocol["ppe"], bounds
        ),
        "ideal_cover_scope": (
            "Exact rational B1 interval conditional on retained ideal-GPM factor "
            "bounds, fixed counts and exact binary64 PPE; no factor independence "
            "assumption. Not a production-float, "
            "historical-geometry or ecological-accuracy bound."
        ),
    }


def _centered_disk_enclosure(
    protocol: dict[str, Any], rows: list[dict[str, Any]]
) -> dict[str, Any]:
    """Authenticate the independent ideal centered-disk interval witness."""
    declared = _read_bound("disk-enclosure-protocol.json", DISK_ENCLOSURE_PROTOCOL_SHA)
    evidence = _read_bound("disk-enclosure-result.json", DISK_ENCLOSURE_RESULT_SHA)
    script = HERE / "disk_enclosure.py"
    if (
        declared["source_protocol_sha256"] != PROTOCOL_SHA
        or declared["source_result_sha256"] != RESULT_SHA
        or declared["source_limits_sha256"] != LIMITS_SHA
        or declared["receiver_radius_m"] != 98
        or declared["land_inner_radius_m"] != 98
        or declared["land_outer_radius_m"] != 100000
        or declared["breakpoints_m"] != [0, 196, 99902, 100098]
        or declared["subdivisions_per_2m_bin"] != [1, 4, 16]
        or declared["precision_bits"] != 192
        or evidence["protocol_sha256"] != DISK_ENCLOSURE_PROTOCOL_SHA
        or evidence["script_sha256"] != hashlib.sha256(script.read_bytes()).hexdigest()
        or evidence["wheel_sha256"] != declared["wheel_sha256"]
        or evidence["precision_bits"] != 192
        or evidence["goal_met"] is not True
        or evidence["scope"]
        != "ideal binary64-input centered disk-annulus; not production rounding or fixed-receiver cutoff"
        or set(evidence["cases"]) != set(protocol["taxa"])
    ):
        raise ValueError("Centered-disk enclosure identity or scope differs")
    for key, value in declared["inputs"].items():
        number = float(key)
        if (
            number.hex() != value["hex"]
            or list(number.as_integer_ratio()) != value["ratio"]
        ):
            raise ValueError("Centered-disk binary input differs")
    if (
        [float(x) for x in ("0.024", "0.031")] != protocol["fall_speed_m_s"]
        or float("0.12") != protocol["gpm_diffusion_coefficient"]
        or float("0.25") != protocol["gpm_turbulence_parameter"]
        or float("3.0") != protocol["wind_m_s"]
    ):
        raise ValueError("Centered-disk source parameters differ")
    bounds = {}
    for row in rows:
        name = row["taxon"]
        case = evidence["cases"][name]
        if set(case) != {"1", "4", "16"}:
            raise ValueError("Centered-disk subdivisions differ")
        intervals = []
        for division in ("1", "4", "16"):
            item = case[division]
            lower_ball = _ball(item["lower_ball"])
            upper_ball = _ball(item["upper_ball"])
            width_ball = _ball(item["width_upper_ball"])
            lower, upper = lower_ball[0], upper_ball[1]
            least_width = upper_ball[0] - lower_ball[1]
            greatest_width = upper_ball[1] - lower_ball[0]
            if (
                not (Fraction(0) <= lower < upper <= Fraction(1))
                or width_ball[1] < least_width
                or width_ball[0] > greatest_width
            ):
                raise ValueError("Centered-disk bounds or width differ")
            intervals.append((lower, upper))
        runtime = Fraction.from_float(float(row["disk_factor"]))
        if (
            not (
                intervals[0][0]
                < intervals[1][0]
                < intervals[2][0]
                < intervals[2][1]
                < intervals[1][1]
                < intervals[0][1]
            )
            or case["16"]["width_goal_met"] is not True
            or intervals[2][1] - intervals[2][0] > Fraction(1, 1000)
            or not intervals[2][0] < runtime < intervals[2][1]
        ):
            raise ValueError("Centered-disk nesting or comparison differs")
        bounds[name] = {"lower": str(intervals[2][0]), "upper": str(intervals[2][1])}
    return {
        "taxa": protocol["taxa"],
        "geometry": "98 m receiver, centered 98–100000 m land annulus",
        "factor_bounds": bounds,
        "ideal_cover_percent_bounds": _annulus_cover_bounds(
            protocol["taxa"], protocol["counts"], protocol["ppe"], bounds
        ),
        "ideal_cover_scope": (
            "Exact rational B1 interval conditional on retained ideal-GPM factor "
            "bounds, fixed counts and exact binary64 PPE; no factor independence "
            "assumption. Not a production-float, historical-geometry or "
            "ecological-accuracy bound."
        ),
    }


def _loess_b1_correspondence(
    protocol: dict[str, Any],
    rows: list[dict[str, Any]],
    input_root: Path,
    historical_source_root: Path | None = None,
) -> dict[str, Any]:
    """Consume the bound same-helper curve substitution and scalar witness."""
    declared = _read_bound("loess-b1-protocol.json", LOESS_B1_PROTOCOL_SHA)
    evidence = _read_bound("loess-b1-result.json", LOESS_B1_RESULT_SHA)
    script = HERE / "loess_b1_control.py"
    if (
        evidence["protocol_sha256"] != LOESS_B1_PROTOCOL_SHA
        or hashlib.sha256(script.read_bytes()).hexdigest() != evidence["script_sha256"]
        or declared["taxa"] != protocol["taxa"]
        or declared["counts"] != protocol["counts"]
        or declared["ppe_binary_hex"] != [float(v).hex() for v in protocol["ppe"]]
        or declared["fall_speed_binary_hex"]
        != [float(v).hex() for v in protocol["fall_speed_m_s"]]
        or len(evidence["rows"]) != len(rows)
        or not evidence["wrong_axis_changed"]
        or not evidence["wrong_ppe_changed"]
    ):
        raise ValueError("Curve substitution lineage or panel differs")
    frozen_root = (
        input_root if historical_source_root is None else historical_source_root
    )
    for name, digest in declared["frozen_files"].items():
        if hashlib.sha256((frozen_root / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Curve substitution source identity differs")
    factors: dict[str, list[float]] = {"loess": [], "direct": []}
    for observed, original in zip(evidence["rows"], rows, strict=True):
        source = float.fromhex(observed["loess_factor_hex"])
        direct = float.fromhex(observed["direct_factor_hex"])
        if (
            abs(source - original["source_lake_loess"]) > 1e-13
            or abs(direct - original["source_lake_direct_gpm"]) > 1e-13
            or observed["factor_delta"] != direct - source
            or observed["predict_calls"] != 144
            or observed["first_array_shape"] != [51]
            or observed["tail_scalar_hex"] != [float(196).hex(), float(100000).hex()]
            or observed["trace_sha256"]
            != "42f84bcbaee48ba674d15c487b686f5a4a7ebeb50e359b8f8c0e056d2a729b3e"
        ):
            raise ValueError("Curve substitution factor or trace differs")
        factors["loess"].append(source)
        factors["direct"].append(direct)
    for label, values in factors.items():
        weights = [
            Fraction(n) / (Fraction.from_float(q) * Fraction.from_float(k))
            for n, q, k in zip(
                declared["counts"], map(float, protocol["ppe"]), values, strict=True
            )
        ]
        exact = [100 * w / sum(weights) for w in weights]
        witness = evidence["b1"][label]
        for value, represented, unrounded, rounded in zip(
            exact,
            witness["exact_percent"],
            witness["unrounded_percent"],
            witness["rounded_percent"],
            strict=True,
        ):
            error = abs(Fraction.from_float(float(unrounded)) - value)
            scaled = value * 1000
            tie = (
                abs(scaled - scaled.numerator // scaled.denominator - Fraction(1, 2))
                / 1000
            )
            if (
                Fraction(represented) != value
                or error > Fraction(1, 10**12)
                or tie <= error
                or Fraction(str(rounded)) != Fraction(round(scaled), 1000)
            ):
                raise ValueError("Scalar cover or rounding witness differs")
    with (input_root / SOURCE_PRODUCT / "numerical/reconstruction.csv").open(
        newline=""
    ) as stream:
        saved = list(csv.DictReader(stream))
    if len(saved) != 1 or evidence["b1"]["loess"]["rounded_percent"] != [
        float(saved[0][name + ".mean"]) for name in declared["taxa"]
    ]:
        raise ValueError("Scalar cover product differs")
    result: dict[str, Any] = {
        "taxa": declared["taxa"],
        "predict_calls": 144,
        "b1": evidence["b1"],
    }
    if historical_source_root is not None:
        result["source_scope"] = "explicit historical source"
        result["source_scope_limits"] = (
            "Frozen source bytes only; other reader calculations use current code. "
            "This does not authenticate historical execution or runtime closure."
        )
    return result


def verify(
    input_root: Path, *, historical_source_root: Path | None = None
) -> dict[str, Any]:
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
    validate_historical_request(
        request,
        input_root=input_root,
        archived_lock=ARCHIVED_LOCK,
    )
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
    annulus = _source_style_enclosure(protocol, rows)
    disk_enclosure = _centered_disk_enclosure(protocol, rows)
    contrast = {}
    for name in protocol["taxa"]:
        annulus_cover = annulus["ideal_cover_percent_bounds"][name]
        disk_cover_bounds = disk_enclosure["ideal_cover_percent_bounds"][name]
        contrast[name] = {
            "lower": str(
                Fraction(disk_cover_bounds["lower"]) - Fraction(annulus_cover["upper"])
            ),
            "upper": str(
                Fraction(disk_cover_bounds["upper"]) - Fraction(annulus_cover["lower"])
            ),
        }
    return {
        "taxa": protocol["taxa"],
        "source_style_quadrature": annulus,
        "centered_disk_quadrature": disk_enclosure,
        "ideal_disk_minus_annulus_percent_bounds": contrast,
        "ideal_contrast_scope": (
            "Conservative interval difference conditional on both saved ideal "
            "factor enclosures and fixed inputs; no independence assumption. "
            "Conventions differ in receiver normalization and cutoff as well as "
            "geometry. Not a bound on production floats or historical observations."
        ),
        "loess_b1_correspondence": _loess_b1_correspondence(
            protocol, rows, input_root, historical_source_root
        ),
        "source_percent": _cover(counts, ppes, source_values),
        "disk_percent": _cover(counts, ppes, disk_values),
        "status": "partial; combined support and numerical limitations remain",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument(
        "--historical-source-root",
        type=Path,
        help="Root containing all original frozen source members; does not replay historical code",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            verify(args.input_root, historical_source_root=args.historical_source_root),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
