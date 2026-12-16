"""Exact count sensitivity for the retained Krageholm two-taxon source panel."""

from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics_dev.essd_reproduction.nordic_coupled.regional_source_support import (
    SOURCE,
    project,
)
from bijux_pollenomics_dev.essd_reproduction.physical_forward.inputs import decode
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.reveals_direction import (
    compare_reveals_direction,
)
from bijux_pollenomics_lra.dispersal.kernels import DispersalFactorK

PROFILE = Path(
    "reports/science/pollen-reconstruction/krageholm-regional-coupled/protocol.json"
)
PROFILE_SHA256 = "a43df56a533efda3f97acc7027aeb65bfb1540ed422941dabe271e3ffc9d498e"


def _sign(value: int) -> int:
    return (value > 0) - (value < 0)


def _det(a: int, b: int, c: int, d: int, x: int = 0, y: int = 0) -> int:
    return (a + x) * (d - y) - (c + y) * (b - x)


def _minimum(a: int, b: int, c: int, d: int) -> tuple[int, int, int]:
    sign = _sign(_det(a, b, c, d))
    if not sign or not a + b or not c + d:
        raise ValueError(
            "Two positive panels with a strict initial direction are required"
        )
    for budget in range(129):
        for x in range(-min(a, budget), min(b, budget) + 1):
            available = budget - abs(x)
            for y in range(-min(c, available), min(d, available) + 1):
                if abs(x) + abs(y) == budget and sign * _det(a, b, c, d, x, y) <= 0:
                    return budget, x, y
    raise ValueError("Minimum relabel budget exceeds the checker limit")


def _run_checker(binary: Path, request: dict[str, Any]) -> None:
    result = subprocess.run(
        [str(binary)],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if result.returncode != 0 or result.stdout.strip() != "accepted":
        raise ValueError("Compiled checker refused the supplied source account")


def _allocate(rows: list[dict[str, Any]], shift: int) -> list[dict[str, int]]:
    remaining = abs(shift)
    witness = []
    for row in rows:
        focal, other = row["panel_counts"]
        take = min(remaining, other if shift > 0 else focal)
        if take:
            change = take if shift > 0 else -take
            witness.append({"sample_id": row["sample_id"], "focal_change": change})
            remaining -= take
    if remaining:
        raise ValueError(
            "Net transfer cannot be allocated to the selected source owners"
        )
    return witness


def requests(account: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Prepare checker inputs from the existing complete source-account owner."""
    samples, windows = account["samples"], account["windows"]
    if (
        len(samples) != 96
        or any(s["selected_age_status"] != "selected_typed_point" for s in samples)
        or any(w["status"] != "supported" for w in windows)
    ):
        raise ValueError("Complete selected-age and six-window support is required")
    owners = []
    for sample in samples:
        age = sample["selected_age"]["age"]
        if isinstance(age, bool) or not float(age).is_integer():
            raise ValueError(
                "Integral represented BP ages are required by this checker"
            )
        focal, other = sample["panel_counts"]
        owners.append(
            {
                "id": sample["sample_id"],
                "age": int(age),
                "focal": focal,
                "other": other,
                "total": sample["pollen_N"],
            }
        )
    claims = [
        {
            "lower": w["window"][0],
            "upper": w["window"][1],
            "ids": w["sample_ids"],
            "focal": w["panel_counts"][0],
            "other": w["panel_counts"][1],
            "total": w["pollen_N"],
        }
        for w in windows
    ]
    roster = {"owners": owners, "windows": claims, "outside": 77}
    pairs = []
    for younger, older in zip(windows, windows[1:], strict=False):
        a, b = younger["panel_counts"]
        c, d = older["panel_counts"]
        budget, x, y = _minimum(a, b, c, d)
        younger_rows = [s for s in samples if s["window"] == younger["window"]]
        older_rows = [s for s in samples if s["window"] == older["window"]]
        pairs.append(
            {
                "checker": {
                    "youngerFocal": a,
                    "youngerOther": b,
                    "olderFocal": c,
                    "olderOther": d,
                    "budget": budget,
                    "youngerShift": x,
                    "olderShift": y,
                },
                "younger_window": younger["window"],
                "older_window": older["window"],
                "younger_witness": _allocate(younger_rows, x),
                "older_witness": _allocate(older_rows, y),
                "panel_difference": str(Fraction(a, a + b) - Fraction(c, c + d)),
                "full_difference": str(
                    Fraction(a, younger["pollen_N"]) - Fraction(c, older["pollen_N"])
                ),
            }
        )
    return roster, pairs


def assess(
    raw: bytes, protocol: dict[str, Any], *, panel_checker: Path, relabel_checker: Path
) -> dict[str, Any]:
    """Check retained bytes and account, then execute both supplied Lean checkers.

    Checker binaries and Python decoding remain caller-trusted; neither proves
    source truth, field validity or permission to redistribute source data.
    """
    if (
        len(raw) != SOURCE["bytes"]
        or hashlib.sha256(raw).hexdigest() != SOURCE["sha256"]
    ):
        raise ValueError("Retained source bytes do not match the declared source")
    account = project(decode(raw), protocol)
    roster, pairs = requests(account)
    _run_checker(panel_checker, roster)
    for pair in pairs:
        _run_checker(relabel_checker, pair["checker"])
    return {"source": SOURCE.copy(), "roster": roster, "comparisons": pairs}


def _window_response_profile(
    profile: dict[str, Any],
    window: list[int],
    scenario: str,
    role: str,
    scale: float,
    ppe: tuple[float, float],
    kernels: tuple[float, float],
    kernel_inputs: dict[str, Any],
) -> dict[str, Any]:
    """Record the represented inputs used for one consumer call.

    The source profile and kernel values are caller-trusted; a content digest
    identifies represented inputs and does not authenticate their scientific origin.
    """
    represented_ppe = (ppe[0] * scale, ppe[1])
    exact = [
        Fraction.from_float(p) * Fraction.from_float(k)
        for p, k in zip(represented_ppe, kernels, strict=True)
    ]
    content = {
        "schema": "krageholm-window-response-profile.v1",
        "source_profile_sha256": PROFILE_SHA256,
        "taxa": list(profile["axis"]),
        "fall_speed_m_s": [
            float(row["fallspeed_m_s"]) for row in profile["parameters"]
        ],
        "window_bp": window,
        "scenario": scenario,
        "role": role,
        "focal_ppe_scale_binary64": scale,
        "ppe_binary64": list(represented_ppe),
        "kernel_inputs": kernel_inputs.copy(),
        "deposition_binary64": list(kernels),
        "rounded_effective_binary64": [
            p * k for p, k in zip(represented_ppe, kernels, strict=True)
        ],
        "exact_represented_effective": [str(value) for value in exact],
        "exact_represented_ratio": str(exact[0] / exact[1]),
    }
    encoded = json.dumps(
        content, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return {"content": content, "sha256": hashlib.sha256(encoded).hexdigest()}


def _response_sensitivity(
    result: dict[str, Any], profile_bytes: bytes, *, ratio_checker: Path
) -> dict[str, Any]:
    """Check ±10% rational response ratios for the pinned working profile.

    Profile and source identity, binary64 kernel values and the executable
    are caller-trusted. Pointwise represented inputs at both extremes and the
    shared ratio are checked against actual REVEALS output. This does not bound
    binary64 error between those points, establish physical support or kernel
    accuracy, or assign probability to the scenario.
    """
    if hashlib.sha256(profile_bytes).hexdigest() != PROFILE_SHA256:
        raise ValueError("Working response profile differs from its declared source")
    profile = decode(profile_bytes)
    if (
        profile["axis"] != ["Betula", "Ulmus"]
        or profile["krag_geometry"]["radius_m"] != 837.0
        or profile["configuration"]["reveals"]["distance_weighting"] != "gpm neutral"
        or profile["configuration"]["reveals"]["fall_speed_profile"]
        != "landclimii-2016-gpm-neutral-analytical-v1"
    ):
        raise ValueError("Unsupported source response profile")
    parameters = profile["parameters"]
    if [row["taxon"] for row in parameters] != profile["axis"]:
        raise ValueError("Working response taxon axis differs")
    kernel_inputs: dict[str, Any] = {
        "receptor": "lake",
        "diameter_m": 1674,
        "method": "gpm neutral",
        "cutoff_m": 100_000,
        "wind_speed_m_s": 3,
    }
    deposition = [
        float(
            DispersalFactorK(
                row["fallspeed_m_s"],
                kernel_inputs["receptor"],
                kernel_inputs["diameter_m"],
                kernel_inputs["method"],
                kernel_inputs["cutoff_m"],
                kernel_inputs["wind_speed_m_s"],
            )
        )
        for row in parameters
    ]
    effective = [
        float(row["ppe"]) * k for row, k in zip(parameters, deposition, strict=True)
    ]
    if any(not (0 < x < float("inf")) for x in effective):
        raise ValueError("Working response factors must be finite and positive")
    baseline = Fraction.from_float(effective[0]) / Fraction.from_float(effective[1])
    ppe = (float(parameters[0]["ppe"]), float(parameters[1]["ppe"]))
    kernels = (deposition[0], deposition[1])
    profiles = []
    for pair in result["comparisons"]:
        source = pair["checker"]
        a, b = source["youngerFocal"], source["youngerOther"]
        c, d = source["olderFocal"], source["olderOther"]
        ad, cb = a * d, c * b
        classification = (
            1
            if 11 * cb < 9 * ad
            else 2
            if 11 * ad < 9 * cb
            else 3
            if 9 * ad < 11 * cb and 9 * cb < 11 * ad
            else 0
        )
        payload = {
            "youngerFocal": a,
            "youngerOther": b,
            "olderFocal": c,
            "olderOther": d,
            "baselineNumerator": baseline.numerator,
            "baselineDenominator": baseline.denominator,
            "classification": classification,
        }
        _run_checker(ratio_checker, payload)
        younger, older = (a, b), (c, d)
        directions = {}
        response_profiles = {}
        for name, young_scale, old_scale in (
            ("lower", 1.1, 0.9),
            ("shared", 1.0, 1.0),
            ("upper", 0.9, 1.1),
        ):
            young_profile = _window_response_profile(
                profile,
                pair["younger_window"],
                name,
                "younger",
                young_scale,
                ppe,
                kernels,
                kernel_inputs,
            )
            old_profile = _window_response_profile(
                profile,
                pair["older_window"],
                name,
                "older",
                old_scale,
                ppe,
                kernels,
                kernel_inputs,
            )
            response_profiles[name] = {"younger": young_profile, "older": old_profile}
            directions[name] = compare_reveals_direction(
                younger,
                older,
                tuple(young_profile["content"]["ppe_binary64"]),
                tuple(old_profile["content"]["ppe_binary64"]),
                tuple(young_profile["content"]["deposition_binary64"]),
                tuple(old_profile["content"]["deposition_binary64"]),
            )
        expected_shared = _sign(ad - cb)
        expected_endpoints = {1: (1, 1), 2: (-1, -1), 3: (-1, 1)}
        if directions["shared"] != expected_shared or (
            classification in expected_endpoints
            and (directions["lower"], directions["upper"])
            != expected_endpoints[classification]
        ):
            raise ValueError(
                "Represented REVEALS direction disagrees with the checked scenario"
            )
        profiles.append(
            {
                "checker": payload,
                "represented_directions": directions,
                "window_response_profiles": response_profiles,
                "younger_window": pair["younger_window"],
                "older_window": pair["older_window"],
            }
        )
    return {
        "profile_sha256": PROFILE_SHA256,
        "deposition": deposition,
        "effective": effective,
        "baseline_ratio": str(baseline),
        "comparisons": profiles,
    }


def assess_with_response(
    raw: bytes,
    protocol: dict[str, Any],
    profile_bytes: bytes,
    *,
    panel_checker: Path,
    relabel_checker: Path,
    ratio_checker: Path,
) -> dict[str, Any]:
    """Bind the working-profile scenario to the validated source account."""
    account = assess(
        raw, protocol, panel_checker=panel_checker, relabel_checker=relabel_checker
    )
    return {
        "account": account,
        "response": _response_sensitivity(
            account, profile_bytes, ratio_checker=ratio_checker
        ),
    }


def comparison_table(result: dict[str, Any]) -> str:
    """Render exact checked differences as percentage points at four decimals."""
    rows = [
        "| Younger BP | Older BP | Two-taxon change (pp) | Full pollen change (pp) | Minimum relabels |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    with localcontext() as context:
        context.prec = 50
        for pair in result["comparisons"]:
            a, b = pair["younger_window"]
            c, d = pair["older_window"]
            panel = Fraction(pair["panel_difference"])
            full = Fraction(pair["full_difference"])
            p = Decimal(panel.numerator) * 100 / Decimal(panel.denominator)
            f = Decimal(full.numerator) * 100 / Decimal(full.denominator)
            rows.append(
                f"| [{a}, {b}) | [{c}, {d}) | {p:+.4f} | {f:+.4f} | "
                f"{pair['checker']['budget']} |"
            )
    return "\n".join(rows)


def response_summary(result: dict[str, Any]) -> str:
    """Render the checked working-profile scenario without probability claims."""
    classes = [row["checker"]["classification"] for row in result["comparisons"]]
    stable = sum(value in (1, 2) for value in classes)
    reversible = sum(value == 3 for value in classes)
    boundary = sum(value == 0 for value in classes)
    baseline = float(Fraction(result["baseline_ratio"]))
    return (
        f"The declared working-profile Betula/Ulmus effective response ratio is "
        f"approximately {baseline:.4f}. Independent ±10% rational ratio changes "
        f"around that positive common baseline leave {stable} of {len(classes)} "
        f"directions strict; {reversible} can reverse and {boundary} are at an "
        f"unresolved boundary."
    )
