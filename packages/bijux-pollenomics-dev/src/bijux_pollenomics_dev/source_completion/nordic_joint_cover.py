"""Exact common-weight tradeoffs between modeled Nordic OL and nested AL."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.reporting.modeled_context.metric_families import EXACT_TAXON_KEYS

SOURCE_SHA256 = "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e"


@dataclass(frozen=True)
class Cell:
    """One paired source cell; OL and AL must share any mixture weight."""

    identity: str
    open_land: Fraction
    agriculture: Fraction


@dataclass(frozen=True)
class Certificate:
    """Common-weight primal mixture and exact dual lower-bound witness."""

    maximum_ol: Fraction
    maximum_al: Fraction
    pure_shortfall: Fraction
    shortfall: Fraction
    weights: tuple[tuple[str, Fraction], ...]
    dual: Fraction


def _validate(cells: tuple[Cell, ...]) -> None:
    if not cells or any(
        not isinstance(c.identity, str)
        or not c.identity
        or not isinstance(c.open_land, Fraction)
        or not isinstance(c.agriculture, Fraction)
        or not 0 <= c.agriculture <= c.open_land <= 100
        for c in cells
    ):
        raise ValueError("Paired modeled OL/AL cells must have valid exact values")
    if len({c.identity for c in cells}) != len(cells):
        raise ValueError("Modeled cell identity is duplicated")


def certify(cells: tuple[Cell, ...], certificate: Certificate) -> None:
    """Refuse altered cell axes, different weights, or invalid primal/dual bounds."""
    _validate(cells)
    ol = max(c.open_land for c in cells)
    al = max(c.agriculture for c in cells)
    if (certificate.maximum_ol, certificate.maximum_al) != (ol, al):
        raise ValueError("Marginal maxima differ from the selected cells")
    deficits = {c.identity: (ol - c.open_land, al - c.agriculture) for c in cells}
    if certificate.pure_shortfall != min(max(d) for d in deficits.values()):
        raise ValueError("Pure-cell bound differs")
    ids = [key for key, _ in certificate.weights]
    if (
        not ids
        or len(ids) != len(set(ids))
        or any(
            k not in deficits or not isinstance(w, Fraction) or w < 0
            for k, w in certificate.weights
        )
        or sum((w for _, w in certificate.weights), Fraction(0)) != 1
        or not isinstance(certificate.dual, Fraction)
        or not 0 <= certificate.dual <= 1
    ):
        raise ValueError("Common mixture weights or dual are invalid")
    a = sum((w * deficits[k][0] for k, w in certificate.weights), Fraction(0))
    b = sum((w * deficits[k][1] for k, w in certificate.weights), Fraction(0))
    if max(a, b) != certificate.shortfall:
        raise ValueError("Common-weight attainable shortfall differs")
    dual = certificate.dual
    if any(
        dual * x + (1 - dual) * y < certificate.shortfall for x, y in deficits.values()
    ):
        raise ValueError("Dual lower bound does not apply to every source cell")


def attained_cover(
    cells: tuple[Cell, ...], certificate: Certificate
) -> tuple[Fraction, Fraction]:
    """Return the paired OL and AL percentages under the certified weights."""
    certify(cells, certificate)
    by_id = {cell.identity: cell for cell in cells}
    return (
        sum(
            (weight * by_id[key].open_land for key, weight in certificate.weights),
            Fraction(0),
        ),
        sum(
            (weight * by_id[key].agriculture for key, weight in certificate.weights),
            Fraction(0),
        ),
    )


def solve(cells: tuple[Cell, ...]) -> Certificate:
    """Find exact minimax shortfall using source cells and two-cell crossings."""
    _validate(cells)
    ol, al = max(c.open_land for c in cells), max(c.agriculture for c in cells)
    d = [(c.identity, ol - c.open_land, al - c.agriculture) for c in cells]
    pure = min(max(x, y) for _, x, y in d)
    candidates: list[tuple[Fraction, tuple[tuple[str, Fraction], ...]]] = [
        (max(x, y), ((identity, Fraction(1)),)) for identity, x, y in d
    ]
    for i, (first, x1, y1) in enumerate(d):
        for second, x2, y2 in d[i + 1 :]:
            numerator = y2 - x2
            denominator = (x1 - y1) - (x2 - y2)
            if denominator == 0:
                continue
            weight = numerator / denominator
            if 0 <= weight <= 1:
                t = weight * x1 + (1 - weight) * x2
                candidates.append((t, ((first, weight), (second, 1 - weight))))
    best, weights = min(candidates, key=lambda item: item[0])
    lower, upper = Fraction(0), Fraction(1)
    for _, x, y in d:
        if x == y:
            if y < best:
                raise ValueError("No valid dual certificate exists")
        elif x > y:
            lower = max(lower, (best - y) / (x - y))
        else:
            upper = min(upper, (best - y) / (x - y))
    if lower > upper:
        raise ValueError("No valid dual certificate exists")
    result = Certificate(ol, al, pure, best, weights, lower)
    certify(cells, result)
    return result


def check_certificate(
    cells: tuple[Cell, ...], certificate: Certificate, checker: Path
) -> None:
    """Check the exact common-weight primal and dual with a trusted Lean build."""
    certify(cells, certificate)
    deficits = [
        (certificate.maximum_ol - c.open_land, certificate.maximum_al - c.agriculture)
        for c in cells
    ]
    scale = math.lcm(
        certificate.shortfall.denominator,
        certificate.pure_shortfall.denominator,
        *(v.denominator for pair in deficits for v in pair),
    )
    weight_map = dict(certificate.weights)
    weight_scale = math.lcm(*(weight.denominator for weight in weight_map.values()))
    request = {
        "cells": [
            {
                "first": int(a * scale),
                "second": int(b * scale),
                "weight": int(weight_map.get(c.identity, Fraction(0)) * weight_scale),
            }
            for c, (a, b) in zip(cells, deficits, strict=True)
        ],
        "lambda": certificate.dual.numerator,
        "scale": certificate.dual.denominator,
        "bound": int(certificate.shortfall * scale),
        "pure": int(certificate.pure_shortfall * scale),
    }
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(request, sort_keys=True, separators=(",", ":")).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Formal common-weight certificate refused")


def retained_panels(path: Path) -> dict[tuple[str, int, int], tuple[Cell, ...]]:
    """Read paired decimals from the pinned source, excluding unavailable mass."""
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("LandClim source identity differs")
    source: dict[str, Any] = json.loads(raw, parse_float=Decimal)
    grouped: dict[tuple[str, int, int], list[Cell]] = {}
    seen: set[str] = set()
    for feature in source["features"]:
        p = feature["properties"]
        if p.get("dataset_id") != "937075":
            continue
        identity = p["record_id"]
        if identity in seen:
            raise ValueError("Modeled source record identity is duplicated")
        seen.add(identity)
        if p["quality_class"] == "no_pollen_data":
            continue
        if p["quality_class"] not in ("high", "low"):
            raise ValueError("Modeled source quality is invalid")
        values = p["reconstruction_values"]
        if all(values[k] == 0 for k in EXACT_TAXON_KEYS):
            continue
        key = (p["country"], p["time_start_bp"], p["time_end_bp"])
        grouped.setdefault(key, []).append(
            Cell(
                p["parent_grid_record_id"],
                Fraction(values["OL"]),
                Fraction(values["AL"]),
            )
        )
    if len(seen) != 1875:
        raise ValueError("Modeled source roster differs")
    return {k: tuple(v) for k, v in grouped.items()}
