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
