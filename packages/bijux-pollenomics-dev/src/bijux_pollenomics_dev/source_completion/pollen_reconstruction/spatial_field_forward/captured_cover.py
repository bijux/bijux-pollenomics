"""Exact conditional comparisons for captured two-anchor forward predictions."""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.closed_cover import (
    checked_equivalent_cover,
)


@dataclass(frozen=True)
class CoverEvidence:
    """Exact deviations of a captured binary64 result from the checked model."""

    context_id: str
    anchor_closure_residuals: tuple[Fraction, Fraction]
    equivalent_cover: Fraction
    equivalent_weight: Fraction
    saved_pollen_residuals: tuple[Fraction, Fraction]
    normalization_effect: Fraction


def _number(value: Any) -> Fraction:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Expected a finite captured number")
    return Fraction(value)


def _pollen(
    covers: list[list[Fraction]], factors: list[list[Fraction]], ppe: list[Fraction]
) -> Fraction:
    mass = [
        ppe[i] * sum(factors[i][j] * covers[j][i] for j in range(2)) for i in range(2)
    ]
    return mass[0] / sum(mass)


def _matches_source(
    record: dict[str, Any], owner: dict[str, Any], window: list[int], index: int
) -> bool:
    return (
        all(
            record[field] == owner[field]
            for field in ("site_id", "dataset_id", "collection_unit_id")
        )
        and record["window"] == window
        and record["sample_ids"] == owner["expected_window_sample_ids"][index]
    )


def compare_capture(
    raw: bytes,
    expected_sha256: str,
    protocol_raw: bytes,
    protocol_sha256: str,
    checker: Path,
    *,
    fixed_site_cover_inputs: bool = False,
    identity_checker: Path | None = None,
) -> tuple[CoverEvidence, ...]:
    """Authenticate a caller-supplied packet, then compare its represented values.

    The caller establishes the digest's authority and permission to access the packet.
    The checker proves arithmetic conditional on normalized covers and represented
    coefficients; it does not establish physical geometry or source provenance.
    When selected, the fixed-site contract compares repeated covers only when
    the captured owner, window, samples, counts, factors and PPE all match.
    The caller must establish that this deterministic model applies.
    """
    if identity_checker is not None and not fixed_site_cover_inputs:
        raise ValueError("Identity checker requires the declared fixed-site contract")
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Capture digest differs")
    if hashlib.sha256(protocol_raw).hexdigest() != protocol_sha256:
        raise ValueError("Protocol digest differs")
    packet = json.loads(raw)
    protocol = json.loads(protocol_raw)
    if protocol.get(
        "schema_version"
    ) != "spatial-field-forward-protocol.v1" or protocol.get("projected_axis") != [
        "Betula",
        "Ulmus",
    ]:
        raise ValueError("Protocol schema or axis differs")
    owners = {row["id"]: row for row in protocol["cores"]}
    if len(owners) != len(protocol["cores"]) or len(owners) != 3:
        raise ValueError("Protocol owner roster differs")
    edges = protocol["window_edges_native_bp"]
    if len(edges) != 7 or any(
        a >= b for a, b in zip(edges[:-1], edges[1:], strict=True)
    ):
        raise ValueError("Protocol windows differ")
    if packet.get("schema_version") not in (
        "spatial-field-forward-predictions.v1",
        "spatial-field-forward-predictions.v2",
    ) or packet.get("axis") != ["Betula", "Ulmus"]:
        raise ValueError("Capture schema or taxon axis differs")
    geometry = {}
    for row in packet["geometry"]:
        if row["core"] in geometry:
            raise ValueError("Duplicate geometry")
        geometry[row["core"]] = row
    if set(geometry) != set(owners):
        raise ValueError("Geometry roster differs")
    windows = list(zip(edges[:-1], edges[1:], strict=True))
    expected = {f"{core}:{a}:{b}" for core in geometry for a, b in windows}
    ppe = [_number(v) for v in packet["ppe"]]
    if len(ppe) != 2 or any(v <= 0 for v in ppe):
        raise ValueError("PPE axis differs")
    out = []
    seen = set()
    cover_by_input: dict[tuple[object, ...], tuple[Fraction, ...]] = {}
    identity_entries: list[dict[str, Any]] = []
    for context in packet["contexts"]:
        key = context["context_id"]
        if key not in expected or key in seen:
            raise ValueError("Context roster differs")
        seen.add(key)
        core = context["target"]["core"]
        if (
            core != context["geometry_core"]
            or key
            != f"{core}:{context['target']['window'][0]}:{context['target']['window'][1]}"
        ):
            raise ValueError("Context identity differs")
        owner = owners[core]
        window = context["target"]["window"]
        index = windows.index(tuple(window))
        if not _matches_source(context["target"], owner, window, index):
            raise ValueError("Target source identity differs")
        g = geometry[core]
        anchors = context["training"]
        if (
            len(anchors) != 2
            or [a["core"] for a in anchors] != g["anchor_order"]
            or set(g["anchor_order"]) != set(geometry) - {core}
        ):
            raise ValueError("Anchor identity differs")
        if any(
            not _matches_source(anchor, owners[anchor["core"]], window, index)
            for anchor in anchors
        ):
            raise ValueError("Anchor source identity differs")
        if [t["taxon"] for t in g["taxa"]] != packet["axis"]:
            raise ValueError("Geometry taxon axis differs")
        covers = [[_number(v) for v in a["cover"]] for a in anchors]
        if any(len(a) != 2 or min(a) < 0 or sum(a) <= 0 for a in covers):
            raise ValueError("Invalid anchor cover")
        if fixed_site_cover_inputs:
            for anchor, cover_values in zip(anchors, covers, strict=True):
                counts = anchor.get("counts")
                raw_factors = anchor.get("homogeneous_factors")
                if (
                    not isinstance(counts, list)
                    or len(counts) != 2
                    or any(type(value) is not int or value < 0 for value in counts)
                    or sum(counts) <= 0
                    or not isinstance(raw_factors, list)
                    or len(raw_factors) != 2
                ):
                    raise ValueError("Invalid fixed-site inputs")
                fixed_factors = tuple(_number(value) for value in raw_factors)
                if any(value <= 0 for value in fixed_factors):
                    raise ValueError("Invalid fixed-site inputs")
                identity = (
                    anchor["core"],
                    anchor["site_id"],
                    anchor["dataset_id"],
                    anchor["collection_unit_id"],
                    tuple(window),
                    tuple(anchor["sample_ids"]),
                    tuple(counts),
                    fixed_factors,
                    tuple(ppe),
                )
                represented = tuple(cover_values)
                if identity_checker is not None:

                    def rational(value: Fraction) -> dict[str, int]:
                        return {
                            "numerator": value.numerator,
                            "denominator": value.denominator,
                        }

                    identity_entries.append(
                        {
                            "key": {
                                "core": anchor["core"],
                                "site": anchor["site_id"],
                                "dataset": anchor["dataset_id"],
                                "unit": anchor["collection_unit_id"],
                                "window": window,
                                "samples": anchor["sample_ids"],
                                "counts": counts,
                                "factors": [rational(value) for value in fixed_factors],
                                "ppe": [rational(value) for value in ppe],
                            },
                            "cover": [rational(value) for value in cover_values],
                        }
                    )
                previous = cover_by_input.setdefault(identity, represented)
                if previous != represented:
                    raise ValueError(
                        "Repeated fixed-site cover differs for identical inputs"
                    )
        factors = [
            [_number(v) for v in t["primary"]["anchor_factors"]] for t in g["taxa"]
        ]
        if any(len(a) != 2 or min(a) <= 0 for a in factors):
            raise ValueError("Invalid anchor factors")
        normalized = [[v / sum(a) for v in a] for a in covers]
        shares = [a[0] / sum(a) for a in factors]
        cover, weight = checked_equivalent_cover(
            normalized[0][0], normalized[1][0], shares[0], shares[1], checker
        )

        actual = _pollen(covers, factors, ppe)
        corrected = _pollen(normalized, factors, ppe)
        first_mass = ppe[0] * sum(factors[0]) * cover
        second_mass = ppe[1] * sum(factors[1]) * (1 - cover)
        if first_mass / (first_mass + second_mass) != corrected:
            raise ValueError("Checked cover does not reproduce normalized deposition")
        family = context["families"]["spatial_cover_idw_forward"]
        if family["status"] != "predicted" or len(family["pollen_fraction"]) != 2:
            raise ValueError("Spatial output differs")
        saved = [_number(v) for v in family["pollen_fraction"]]
        if any(not 0 <= value <= 1 for value in saved):
            raise ValueError("Spatial prediction out of range")
        out.append(
            CoverEvidence(
                key,
                (sum(covers[0], Fraction(0)) - 1, sum(covers[1], Fraction(0)) - 1),
                cover,
                weight,
                (abs(saved[0] - actual), abs(saved[1] - (1 - actual))),
                corrected - actual,
            )
        )
    if seen != expected:
        raise ValueError("Context roster incomplete")
    if identity_checker is not None:
        try:
            response = subprocess.run(
                [str(identity_checker)],
                input=json.dumps({"entries": identity_entries}).encode(),
                capture_output=True,
                check=False,
                timeout=30,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ValueError("Fixed-cover identity checker could not run") from error
        if (response.returncode, response.stdout) != (
            0,
            b"fixed-cover-identity-accepted\n",
        ):
            raise ValueError("Fixed-cover identity checker refused")
    return tuple(out)
