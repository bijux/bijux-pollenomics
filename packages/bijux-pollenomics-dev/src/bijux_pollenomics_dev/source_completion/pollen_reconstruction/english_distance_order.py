"""Check finite source-distance ordering in the retained English receiver report."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
import hashlib
from itertools import combinations
import json
from pathlib import Path
from typing import Any

REPORT_SHA256 = "60028a7eb11e87e04107b5ce94061e2704722418995a19431f6a5a8eafc8bf1d"


def _number(value: object) -> Fraction:
    if type(value) is int:
        assert isinstance(value, int)
        number = Fraction(value)
    elif type(value) is Fraction:
        assert isinstance(value, Fraction)
        number = value
    else:
        raise ValueError("Receiver response requires positive finite recorded values")
    if number <= 0:
        raise ValueError("Receiver response requires positive finite recorded values")
    return number


def compare_responses(faster: Sequence[object], slower: Sequence[object]) -> str:
    """Compare normalized cumulative masses exactly on the same finite rings."""
    if len(faster) != 4 or len(slower) != 4:
        raise ValueError("Receiver response requires four ordered ring values")
    left = [_number(value) for value in faster]
    right = [_number(value) for value in slower]
    left_total, right_total = sum(left), sum(right)
    differences = [
        sum(left[:end]) * right_total - sum(right[:end]) * left_total
        for end in range(1, 5)
    ]
    if all(value == 0 for value in differences):
        return "tie"
    if all(value >= 0 for value in differences):
        return "ahead"
    return "not_ordered"


def inspect_report(path: Path, *, checker: str | None = None) -> dict[str, Any]:
    """Verify and analyze the pinned report; this does not recompute its kernels."""
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != REPORT_SHA256:
        raise ValueError("Receiver report identity differs")
    report = json.loads(raw, parse_float=Fraction)
    if report["schema_version"] != "circular-receiver-domain-publication.v1":
        raise ValueError("Receiver report schema differs")
    taxa = report["taxa"]
    parameters = report["parameters"]
    tables = report["response_tables"]
    if (
        len(taxa) != 30
        or len(set(taxa)) != 30
        or [row["taxon"] for row in parameters] != taxa
        or len(tables) != 15
    ):
        raise ValueError("Receiver source identities differ")
    speeds = [_number(row["fallspeed_m_s"]) for row in parameters]
    counts = {"ahead": 0, "tie": 0, "not_ordered": 0}
    checked_pairs: list[tuple[Sequence[object], Sequence[object]]] = []
    for site, table in tables.items():
        bounds = table["ring_bounds_m"]
        if (
            table["target"] != site
            or table["status"] != "evaluated"
            or table["profile"] != "conditional-isotropic-gpm-disk-annulus"
            or len(bounds) != 4
            or bounds[0][0] != table["receiver_radius_m"]
            or [item[1] for item in bounds] != [500, 1000, 10000, 100000]
            or any(bounds[i][1] != bounds[i + 1][0] for i in range(3))
            or any(_number(high) <= _number(low) for low, high in bounds)
        ):
            raise ValueError("Receiver finite ring geometry differs")
        matrix = table["full_k"]
        if len(matrix) != 4 or any(len(row) != len(taxa) for row in matrix):
            raise ValueError("Receiver response axes differ")
        for i, j in combinations(range(len(taxa)), 2):
            if speeds[i] < speeds[j]:
                i, j = j, i
            left = [row[i] for row in matrix]
            right = [row[j] for row in matrix]
            result = compare_responses(left, right)
            if speeds[i] == speeds[j] and result != "tie":
                raise ValueError(
                    "Equal settling speeds have unequal recorded responses"
                )
            counts[result] += 1
            if checker is not None:
                checked_pairs.append((left, right))
                if len(checked_pairs) == 128:
                    checked_response_pairs(checked_pairs, checker)
                    checked_pairs.clear()
    if checker is not None and checked_pairs:
        checked_response_pairs(checked_pairs, checker)
    matrix = tables["author:COMERSLA"]["full_k"]
    abies, castanea = taxa.index("Abies.alba"), taxa.index("Castanea")
    abies_values = [_number(row[abies]) for row in matrix]
    castanea_values = [_number(row[castanea]) for row in matrix]
    contrast = abies_values[0] / sum(abies_values) - castanea_values[0] / sum(
        castanea_values
    )
    return {
        "source_sha256": REPORT_SHA256,
        "sites": len(tables),
        "taxa": len(taxa),
        "coefficients": len(tables) * 4 * len(taxa),
        "comparisons": counts,
        "comersla_first_ring_abies_minus_castanea": str(contrast),
        "scope": "Exact recorded decimal coefficients normalized within each taxon on four finite rings; no kernel error bound or physical validation.",
    }


def checked_response_pairs(
    pairs: Sequence[tuple[Sequence[object], Sequence[object]]], checker: str
) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
    """Check one bounded batch of represented orders with independent exact scales.

    The certificate concerns supplied four-ring vectors and every common
    nonincreasing integer weight vector. Source identity, numerical encoding,
    and physical interpretation remain caller premises. No floating error is
    certified. Inputs are trusted; integer size is not bounded before encoding.
    """
    import math
    import subprocess

    if not 1 <= len(pairs) <= 128:
        raise ValueError("Expected a nonempty batch of at most 128 pairs")

    def encode(values: Sequence[object]) -> tuple[int, ...]:
        numbers = [_number(value) for value in values]
        scale = math.lcm(*(number.denominator for number in numbers))
        return tuple(
            number.numerator * (scale // number.denominator) for number in numbers
        )

    encoded = []
    payload = []
    fields = ("first", "second", "third", "fourth")
    for faster, slower in pairs:
        if compare_responses(faster, slower) == "not_ordered":
            raise ValueError("Represented ring responses are not cumulatively ordered")
        left, right = encode(faster), encode(slower)
        encoded.append((left, right))
        payload.append(
            {
                "left": dict(zip(fields, left, strict=True)),
                "right": dict(zip(fields, right, strict=True)),
            }
        )
    result = subprocess.run(
        [checker],
        input=json.dumps({"pairs": payload}).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (result.returncode, result.stdout) != (0, b"accepted\n"):
        raise ValueError("Formal radial order checker refused")
    return encoded


def checked_response_order(
    faster: Sequence[object], slower: Sequence[object], checker: str
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Check one represented pair; the theorem applies to common integer weights."""
    return checked_response_pairs([(faster, slower)], checker)[0]
