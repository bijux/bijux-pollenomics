"""Check the retained synthetic two-landscape transport obstruction."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import inspect
import json
import math
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics_dev.lra_validation import reconstruction_challenge
from bijux_pollenomics_dev.lra_validation.reconstruction_challenge import (
    build_reconstruction_challenge,
)
from bijux_pollenomics_lra.dispersal.kernels import dispersal_factor

PINS = {
    "docs/report/synthetic-validation/reconstruction/report.json": "5023c8d46e58680492ce3bc821d1db6ff10af1c0ad7f7bb75907aa3562e19e84",
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/known_landscape.py": "c052dfdde3b84009bb54192c08406f9f6b76a0759d6a4db0ea0f01d4e1c4d83c",
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/reconstruction_challenge.py": "25ed58da69d5eee40994fde007c8fbcedfa8eefcb369603264cafadead6ba998",
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/kernels.py": "edda8ea5729242c0ac42df5dd3f1ef926fb13aa5e2628063ad2976e128518a96",
}
AXIS = ("conifer", "open_land", "broadleaf")


@dataclass(frozen=True)
class TransportWitness:
    """Conditional exact obstruction and two one-landscape calibration controls."""

    lower_error: Fraction
    cross_ratio: Fraction
    single_fit_errors: tuple[tuple[Fraction, Fraction], ...]
    checker_sha256: str
    source_identities: tuple[tuple[str, str], ...]


def _inputs(repository: Path) -> dict[str, bytes]:
    result = {}
    for name, digest in PINS.items():
        path = repository / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Synthetic transport source is unavailable")
        value = path.read_bytes()
        if hashlib.sha256(value).hexdigest() != digest:
            raise ValueError("Synthetic transport source identity differs")
        result[name] = value
    return result


def _same_loaded_owner(repository: Path, function: Any, relative: str) -> None:
    actual = inspect.getsourcefile(function)
    expected = repository / relative
    if actual is None or Path(actual).resolve(strict=True) != expected.resolve(
        strict=True
    ):
        raise ValueError("Synthetic transport consumer belongs to another checkout")


def _owners(repository: Path, paths: list[str]) -> None:
    _same_loaded_owner(repository, build_reconstruction_challenge, paths[2])
    _same_loaded_owner(repository, dispersal_factor, paths[3])
    _same_loaded_owner(
        repository,
        reconstruction_challenge.build_known_landscape_report,  # type: ignore[attr-defined]
        paths[1],
    )
    _same_loaded_owner(
        repository,
        reconstruction_challenge.build_transport_matched_report,  # type: ignore[attr-defined]
        paths[1],
    )


def inspect_transport(repository: Path, checker: Path) -> TransportWitness:
    """Recheck two synthetic transport cases with one shared response vector."""
    repository = repository.resolve(strict=True)
    snapshots = _inputs(repository)
    paths = list(PINS)
    _owners(repository, paths)
    saved = json.loads(snapshots[paths[0]])
    current = build_reconstruction_challenge().payload()
    current_cases = current["cases"]
    if (
        not isinstance(current_cases, list)
        or len(saved["cases"]) != 8
        or len(current_cases) != 8
    ):
        raise ValueError("Synthetic case roster differs")
    fields = (
        "assumed_ppe",
        "assumed_fall_speed_m_s",
        "input_pollen_fraction",
        "true_vegetation_fraction",
        "reconstructed_vegetation_fraction",
        "independent_expected_deposition",
    )
    for prior, actual in zip(saved["cases"], current_cases, strict=True):
        if (
            prior["case_id"] != actual["case_id"]
            or prior["contract_status"] != "passed"
            or actual["contract_status"] != "passed"
        ):
            raise ValueError("Synthetic case identity differs")
        for field in fields:
            if prior[field].keys() != actual[field].keys() or any(
                type(prior[field][key]) not in (int, float)
                or type(actual[field][key]) not in (int, float)
                or not math.isfinite(prior[field][key])
                or not math.isfinite(actual[field][key])
                or abs(prior[field][key] - actual[field][key]) >= 1e-12
                for key in prior[field]
            ):
                raise ValueError(
                    "Synthetic current consumer differs from retained values"
                )
    selected = [row for row in saved["cases"] if row["control"] == "transport_mismatch"]
    if [row["source_case_id"] for row in selected] != [
        "homogeneous-noise-free",
        "heterogeneous-noise-free",
    ]:
        raise ValueError("Synthetic transport case roster differs")
    pollen: list[dict[str, Fraction]] = []
    target: list[dict[str, Fraction]] = []
    kernels: list[dict[str, Fraction]] = []
    for row, limit in zip(selected, (5000, 8000), strict=True):
        config = row["config"]
        if (
            (
                config["basin_type"],
                config["basin_diameter_m"],
                config["region_cutoff_m"],
                config["distance_weighting"],
            )
            != ("peatland", 350, limit, "gpm neutral")
            or row["assumed_ppe"] != selected[0]["assumed_ppe"]
            or row["assumed_fall_speed_m_s"] != selected[0]["assumed_fall_speed_m_s"]
            or row["source_case"]["assumed_ppe"] != row["assumed_ppe"]
            or row["source_case"]["assumed_fall_speed_m_s"]
            != row["assumed_fall_speed_m_s"]
            or any(set(row[field]) != set(AXIS) for field in fields)
        ):
            raise ValueError("Synthetic geometry or shared parameter identity differs")
        p = {name: Fraction(row["input_pollen_fraction"][name]) for name in AXIS}
        t = {name: Fraction(row["true_vegetation_fraction"][name]) for name in AXIS}
        k = {
            name: Fraction(row["independent_expected_deposition"][name])
            for name in AXIS
        }
        if any(v <= 0 for group in (p, t, k) for v in group.values()):
            raise ValueError("Synthetic transport factors require positive support")
        for name in AXIS:
            actual = dispersal_factor(
                row["assumed_fall_speed_m_s"][name],
                "peatland",
                350,
                "gpm neutral",
                limit,
            )
            if not isinstance(actual, float):
                raise ValueError("Current transport factor is not scalar")
            if abs(k[name] - Fraction(actual)) >= Fraction(1, 10**13):
                raise ValueError(
                    "Current transport factor differs from retained source"
                )
        pollen.append(p)
        target.append(t)
        kernels.append(k)
    x, y = AXIS[:2]

    def pair(group: dict[str, Fraction]) -> Fraction:
        return group[x] / group[y]

    ratio = (pair(pollen[1]) / pair(pollen[0])) / (pair(kernels[1]) / pair(kernels[0]))
    if ratio <= 0:
        raise ValueError("Synthetic cross-ratio lacks positive support")
    low, high = Fraction(0), Fraction(1, 20)

    def excluded(epsilon: Fraction) -> bool:
        t1, t0 = target[1], target[0]
        if epsilon >= min(t1[y], t0[x]):
            return False
        return ratio * (t1[y] - epsilon) * (t0[x] - epsilon) > (t1[x] + epsilon) * (
            t0[y] + epsilon
        )

    if not excluded(low) or excluded(high):
        raise ValueError("Synthetic cross-ratio bracket differs")
    for _ in range(56):
        middle = (low + high) / 2
        if excluded(middle):
            low = middle
        else:
            high = middle
    components = (target[1][x], target[1][y], target[0][x], target[0][y], low)
    scale = math.lcm(*(value.denominator for value in components))
    t1x, t1y, t0x, t0y, epsilon = (int(value * scale) for value in components)
    payload = {
        "n": ratio.numerator,
        "d": ratio.denominator,
        "scale": scale,
        "epsilon": epsilon,
        "t1x": t1x,
        "t1y": t1y,
        "t0x": t0x,
        "t0y": t0y,
    }
    if any(
        type(value) is not int or value < 0 or value.bit_length() > 1024
        for value in payload.values()
    ):
        raise ValueError("Synthetic transport certificate exceeds its domain")
    executable = checker.resolve(strict=True)
    before = hashlib.sha256(executable.read_bytes()).hexdigest()
    done = subprocess.run(
        [str(executable)],
        input=json.dumps(payload).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if done.returncode != 0 or done.stdout != b"accepted\n":
        raise ValueError("Compiled transport checker refused the certificate")
    errors = []
    for own in range(2):
        weights = {
            name: pollen[own][name] / target[own][name] / kernels[own][name]
            for name in AXIS
        }
        per = []
        for i in range(2):
            raw = {
                name: pollen[i][name] / (kernels[i][name] * weights[name])
                for name in AXIS
            }
            total = sum(raw.values(), Fraction())
            per.append(max(abs(raw[name] / total - target[i][name]) for name in AXIS))
        if per[own] >= Fraction(1, 10**14) or per[1 - own] <= low:
            raise ValueError("Synthetic single-landscape calibration differs")
        errors.append((per[0], per[1]))
    if (
        hashlib.sha256(executable.read_bytes()).hexdigest() != before
        or _inputs(repository) != snapshots
    ):
        raise ValueError(
            "Synthetic transport source or checker changed during analysis"
        )
    _owners(repository, paths)
    return TransportWitness(
        low,
        ratio,
        tuple(errors),
        before,
        tuple(
            (name, hashlib.sha256(value).hexdigest())
            for name, value in sorted(snapshots.items())
        ),
    )
