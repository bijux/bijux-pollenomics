"""Compare retained Bökesjön output with exact input and binary64 rounding witnesses."""

from __future__ import annotations

import csv
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

ROOT = Path(
    "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals"
)
PINS = {
    "request.json": "c5aea451438bda9f6dede0269fc1b03549702540cabeb6bc693908f2c791da8c",
    "numerical/reconstruction.csv": "c70757ce8f38756fddc885c36c2ddf67e9c318f78f5dbc0ff99d90455137366a",
    "numerical/deposition_factors.csv": "41b4b3530c738cd15a473235cc81c3d21d25ce5fb4a00ab465fd05927e622826",
}


def nearest_even_thousandth(value: Fraction) -> Fraction:
    """Round an exact nonnegative percentage to a nearest-even thousandth."""
    if value < 0 or value > 100:
        raise ValueError("Percentage must be within 0–100")
    scaled = value * 1000
    whole, remainder = divmod(scaled.numerator, scaled.denominator)
    increment = 2 * remainder > scaled.denominator or (
        2 * remainder == scaled.denominator and whole % 2 == 1
    )
    return Fraction(whole + int(increment), 1000)


def inspect(repository: Path) -> list[dict[str, Any]]:
    """Authenticate retained bytes and compare their values under two witnesses.

    This does not authenticate historical ecology or prove a universal rounding
    rule. The pre-round values are a fresh current-engine evaluation using the
    saved factors, not retained samples from the historical run.
    """
    base = repository / ROOT
    raw = {name: (base / name).read_bytes() for name in PINS}
    if any(
        hashlib.sha256(raw[name]).hexdigest() != digest for name, digest in PINS.items()
    ):
        raise ValueError("Retained Bökesjön source identity differs")
    request = json.loads(raw["request.json"])
    taxa = request["taxa"]
    parameters = request["parameters"]
    counts = request["regional"]["samples"][0]["counts"]
    factors = list(
        csv.DictReader(raw["numerical/deposition_factors.csv"].decode().splitlines())
    )
    output = list(
        csv.DictReader(raw["numerical/reconstruction.csv"].decode().splitlines())
    )
    if (
        taxa != ["Betula", "Fraxinus", "Ulmus"]
        or [p["taxon"] for p in parameters] != taxa
        or [r["index"] for r in factors] != taxa
        or len(output) != 1
    ):
        raise ValueError("Retained taxon axes differ")
    ppe = [float(parameter["ppe"]) for parameter in parameters]
    deposition = [float(row["K"]) for row in factors]
    weights = [
        Fraction(count) / (Fraction.from_float(alpha) * Fraction.from_float(k))
        for count, alpha, k in zip(counts, ppe, deposition, strict=True)
    ]
    total = sum(weights, Fraction())
    if total <= 0 or any(weight < 0 for weight in weights):
        raise ValueError("Invalid represented normalization support")
    raw_cover = reveals_cover(counts, ppe, deposition, round_digits=None)
    rounded_cover = reveals_cover(counts, ppe, deposition)
    result = []
    for index, taxon in enumerate(taxa):
        ideal = 100 * weights[index] / total
        represented = Fraction.from_float(float(raw_cover[index]))
        emitted = Fraction(output[0][f"{taxon}.mean"])
        result.append(
            {
                "taxon": taxon,
                "ideal_percent": ideal,
                "represented_percent": represented,
                "emitted_percent": emitted,
                "ideal_nearest_even": nearest_even_thousandth(ideal),
                "represented_nearest_even": nearest_even_thousandth(represented),
                "current_source_rounding": Fraction(str(float(rounded_cover[index]))),
            }
        )
    if any(
        hashlib.sha256((base / name).read_bytes()).hexdigest() != digest
        for name, digest in PINS.items()
    ):
        raise ValueError("Retained Bökesjön source identity changed during reading")
    return result
