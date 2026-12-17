"""Audit retained, paired physical-versus-direct pollen replicate scores.

The input identities and existing freeze establish the positional replicate
axis. This post-freeze audit neither samples nor infers pairing from RNG seeds.
"""

from __future__ import annotations

from collections.abc import Sequence
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any

import numpy as np

RECEIPTS = {
    "signed": "cb0e9db1f106296b8a29a72ef3d1ea1b585aeb42604b432111b02ee997e8584b",
    "conditioned": "ad6ddb5df22e6796e01470ff38db0bb1b9f6fd80058257f08ad19eac8075ac2c",
}
METHODS = ("training_mean", "nearest_site", "inverse_distance_squared")


def win_counts(
    gains: Sequence[float | None], *, checker: str | None = None
) -> dict[str, int | float]:
    """Count positive physical gains and bound the fraction of all attempts.

    A positive gain means direct MAE exceeds physical MAE; None is unresolved,
    not a tie or a loss. Exact float equality defines a tie.
    """
    if not gains:
        raise ValueError("A nonempty attempted replicate axis is required")
    wins = losses = ties = missing = 0
    codes = []
    for value in gains:
        if value is None:
            missing += 1
            codes.append(0)
        elif type(value) not in (float, int) or not np.isfinite(value):
            raise ValueError("Replicate gains must be finite or missing")
        elif value > 0:
            wins += 1
            codes.append(1)
        elif value < 0:
            losses += 1
            codes.append(2)
        else:
            ties += 1
            codes.append(3)
    if checker is not None:
        request = {
            "codes": codes,
            "wins": wins,
            "losses": losses,
            "ties": ties,
            "missing": missing,
        }
        process = subprocess.run(
            [checker],
            input=json.dumps(request).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        if (process.returncode, process.stdout) != (0, b"accepted\n"):
            raise ValueError("Formal paired outcome checker refused")
    return {
        "attempted": len(gains),
        "defined": wins + losses + ties,
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "missing": missing,
        "attempted_win_lower": wins / len(gains),
        "attempted_win_upper": (wins + missing) / len(gains),
    }


def _read_object(root: Path, digest: str, size: int | None = None) -> dict[str, Any]:
    path = root / digest[:2] / digest
    body = path.read_bytes()
    if (size is not None and len(body) != size) or hashlib.sha256(
        body
    ).hexdigest() != digest:
        raise ValueError("Retained object identity differs")
    value = json.loads(body)
    if not isinstance(value, dict):
        raise ValueError("Retained object must be a JSON object")
    return value


def _composition(values: object) -> np.ndarray[Any, Any]:
    if (
        type(values) is not list
        or len(values) != 2
        or any(
            type(value) not in (int, float)
            or not np.isfinite(value)
            or not 0 <= value <= 1
            for value in values
        )
        or abs(sum(values) - 1) > 1e-9
    ):
        raise ValueError("Defined prediction must be a closed two-taxon composition")
    return np.asarray(values, dtype=float)


def audit(root: Path, profile: str, *, checker: str | None = None) -> dict[str, Any]:
    """Audit one pinned historical population; never combine the two profiles."""
    if profile not in RECEIPTS:
        raise ValueError("Unknown retained profile")
    receipt = _read_object(root, RECEIPTS[profile])
    products = receipt["products"]
    loaded = {
        name: _read_object(root, info["sha256"], info["bytes"])
        for name, info in products.items()
    }
    manifest_ref = receipt["prediction_manifest"]
    manifest = _read_object(root, manifest_ref["sha256"], manifest_ref["bytes"])
    if manifest["schema_version"] != "coupled-pollen-bootstrap-freeze.v1" or any(
        manifest["files"][name] != products[name]
        for name in ("inputs", "draws", "predictions")
    ):
        raise ValueError("Prediction freeze does not bind retained inputs and draws")
    summary = loaded["summary"]
    if (
        summary["outcome_access"]["prediction_manifest_sha256"]
        != manifest_ref["sha256"]
        or summary["outcome_access"]["readback_verified"] is not True
    ):
        raise ValueError("Outcome access lacks the retained prediction freeze")
    cases = loaded["predictions"]["cases"]
    cases = sorted(cases, key=lambda row: row["case_id"])
    expected_cases = 3 if profile == "signed" else 18
    ids = [row["case_id"] for row in cases]
    case_targets = [(row["case_id"], row["target_id"]) for row in cases]
    input_cases = loaded["inputs"]["cases"]
    if (
        len(ids) != expected_cases
        or len(set(ids)) != expected_cases
        or len({target for _, target in case_targets}) != expected_cases
        or len(input_cases) != expected_cases
        or set(case_targets)
        != {(row["case_id"], row["target_id"]) for row in input_cases}
        or loaded["draws"]["replicates"] != 1024
    ):
        raise ValueError("Retained case or replicate axis differs")
    observed = summary["score_diagnostics"]["observed"]
    targets = {row["case_id"]: row for row in observed}
    owners = {row["owner_id"]: row for row in loaded["inputs"]["owners"]}
    if (
        len(observed) != expected_cases
        or len(targets) != expected_cases
        or set(targets) != set(ids)
        or len(owners) != len(loaded["inputs"]["owners"])
    ):
        raise ValueError("Target or owner identities differ")
    for case in cases:
        target = targets[case["case_id"]]
        if (
            case["target_id"] != target["target_id"]
            or case["axis"] != ["Betula", "Ulmus"]
            or case["replicates"] != 1024
            or case.get("analytical_cover_policy")
            != (None if profile == "signed" else "clip-and-renormalize")
        ):
            raise ValueError("Case, target or taxon axis differs")
        counts = owners[case["target_id"]]["counts"]
        if (
            target["counts"] != counts
            or len(counts) != 2
            or any(type(value) is not int or value < 0 for value in counts)
            or sum(counts) <= 0
        ):
            raise ValueError("Target counts differ")
        expected = np.asarray(counts, dtype=float) / sum(counts)
        if not np.array_equal(expected, _composition(target["pollen_fraction"])):
            raise ValueError("Target pollen identity differs")
    output = {}
    for method in METHODS:
        for case in cases:
            row = case["methods"][method]
            if any(
                len(row[field]) != 1024
                for field in ("pollen", "direct_pollen", "valid_mask", "refusals")
            ) or any(type(value) is not bool for value in row["valid_mask"]):
                raise ValueError("Prediction replicate axis differs")
            if any(
                (refusal is None) != valid
                for refusal, valid in zip(
                    row["refusals"], row["valid_mask"], strict=True
                )
            ):
                raise ValueError("Prediction refusals differ from defined mask")
        gains: list[float | None] = []
        for index in range(1024):
            physical = []
            direct = []
            for case in cases:
                row = case["methods"][method]
                if not row["valid_mask"][index]:
                    break
                truth = _composition(targets[case["case_id"]]["pollen_fraction"])
                p = _composition(row["pollen"][index])
                d = _composition(row["direct_pollen"][index])
                physical.append(float(np.mean(np.abs(p - truth))))
                direct.append(float(np.mean(np.abs(d - truth))))
            gains.append(
                float(np.mean(direct) - np.mean(physical))
                if len(physical) == expected_cases
                else None
            )
        counts = win_counts(gains, checker=checker)
        reference = summary["score_diagnostics"]["aggregate"][method]
        if (
            reference["case_ids"] != ids
            or reference["physical_minus_direct"]["defined_replicates"]
            != counts["defined"]
        ):
            raise ValueError("Saved paired score population differs")
        defined = np.asarray([value for value in gains if value is not None])
        saved = reference["physical_minus_direct"]
        if saved["quantile_method"] != "linear" or not len(defined):
            raise ValueError("Saved quantile convention or population differs")
        if not np.isclose(
            float(np.mean(-defined)),
            saved["conditional"]["mean"][0],
            rtol=0,
            atol=1e-12,
        ):
            raise ValueError("Saved paired gain mean differs")
        for q in (0.025, 0.5, 0.975):
            actual = float(np.quantile(-defined, q, method="linear"))
            expected = saved["conditional"]["empirical_quantiles"][str(q)][0]
            if not np.isclose(actual, expected, rtol=0, atol=1e-12):
                raise ValueError("Saved paired gain quantile differs")
        output[method] = {
            **counts,
            "minimum_absolute_defined_gain": float(np.min(np.abs(defined))),
        }
    return {"profile": profile, "case_count": expected_cases, "methods": output}
