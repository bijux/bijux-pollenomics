"""Bind finite counting to an identified represented spatial-result snapshot."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import json
from math import isfinite
from typing import Any

from bijux_pollenomics.analysis.lra_validation.contracts import (
    canonical_json,
    manifest_sha256,
)
from bijux_pollenomics.analysis.lra_validation.metrics import closed_composition

from .finite_counting import (
    CountingMixture,
    PollenAtom,
    _digest,
    finite_counting_mixture,
)


@dataclass(frozen=True)
class SpatialAtomIdentity:
    """One represented atom's source and prediction identities and disposition."""

    atom_id: str
    atom_sha256: str
    source_evidence_sha256: str
    prediction_sha256: str | None
    status: str
    reason_code: str | None


@dataclass(frozen=True)
class SpatialCounting:
    """Exact conditional model bound to one represented spatial-result receipt."""

    result_sha256: str
    law_evidence_sha256: str
    temporal_support_id: str
    axis_verified_from_successful_atom: bool
    atom_identities: tuple[SpatialAtomIdentity, ...]
    mixture: CountingMixture


def from_spatial_result(
    source: dict[str, Any],
    *,
    expected_result_sha256: str,
    taxa: tuple[str, ...],
    effort: int,
    effort_evidence_sha256: str,
) -> SpatialCounting:
    """Capture source rows and compose a declared ideal multinomial law.

    The expected digest identifies caller-supplied content; it does not verify
    its empirical source, probability law, independence or field coverage.
    Each represented binary64 pollen vector is explicitly reclosed as exact
    rational weights, a separate profile from the observation engine's binary64
    closure. No unconditional result survives positive refused mass.
    """
    if not _digest(expected_result_sha256):
        raise ValueError("Caller must supply a canonical spatial-result identity")
    copied = json.loads(canonical_json(source))
    canonical = copied.pop("canonical_result_json", None)
    declared = copied.pop("result_sha256", None)
    if (
        declared != expected_result_sha256
        or canonical != canonical_json(copied)
        or manifest_sha256(copied) != expected_result_sha256
    ):
        raise ValueError("Spatial-result content differs from the caller-held identity")
    if (
        copied.get("schema_version") != "lra-withheld-spatial-joint-uncertainty.v3"
        or copied.get("outcome_accesses") != []
    ):
        raise ValueError("Unsupported spatial-result scope")
    law_identity = copied.get("law_evidence_sha256")
    support = copied.get("temporal_support_id")
    rows, ids = copied.get("rows"), copied.get("draw_ids")
    if (
        not _digest(law_identity)
        or type(support) is not str
        or not support
        or support != support.strip()
        or type(rows) is not list
        or type(ids) is not list
        or not rows
        or len(rows) != len(ids)
    ):
        raise ValueError("Spatial-result roster or identity differs")
    atoms: list[PollenAtom] = []
    identities: list[SpatialAtomIdentity] = []
    verified_axis = False
    for row, expected_id in zip(rows, ids, strict=True):
        if (
            type(row) is not dict
            or row.get("draw_id") != expected_id
            or row.get("bin_id") != support
        ):
            raise ValueError("Spatial atom owner or temporal support differs")
        atom_id, atom_sha, evidence_sha = (
            row.get("draw_id"),
            row.get("atom_sha256"),
            row.get("source_evidence_sha256"),
        )
        mass = row.get("mass")
        if (
            type(atom_id) is not str
            or not atom_id
            or not _digest(atom_sha)
            or not _digest(evidence_sha)
            or type(mass) is not dict
            or set(mass) != {"numerator", "denominator"}
            or type(mass["numerator"]) is not int
            or type(mass["denominator"]) is not int
            or mass["denominator"] <= 0
        ):
            raise ValueError("Spatial atom identity or mass differs")
        weight = Fraction(mass["numerator"], mass["denominator"])
        status = row.get("status")
        prediction_id: str | None = None
        probabilities: tuple[Fraction, ...] | None = None
        if status == "success":
            prediction_id = row.get("prediction_sha256")
            coordinates, values = row.get("coordinates"), row.get("values")
            if (
                not _digest(prediction_id)
                or type(coordinates) is not list
                or type(values) is not list
                or len(coordinates) != len(values)
            ):
                raise ValueError("Successful spatial atom fields differ")
            pollen: list[tuple[str, Fraction]] = []
            for coordinate, value in zip(coordinates, values, strict=True):
                if (
                    type(coordinate) is not dict
                    or set(coordinate) != {"role", "taxon", "unit"}
                    or coordinate["role"] not in ("pollen", "vegetation")
                    or coordinate["unit"] != "fraction"
                    or type(value) not in (int, float)
                    or not isfinite(value)
                    or not 0 <= value <= 1
                ):
                    raise ValueError("Spatial atom coordinates or fractions differ")
                if coordinate["role"] == "pollen":
                    pollen.append(
                        (coordinate["taxon"], Fraction.from_float(float(value)))
                    )
            if tuple(name for name, _ in pollen) != taxa:
                raise ValueError("Spatial atom pollen taxon axis differs")
            closed_composition({name: float(value) for name, value in pollen})
            denominator = sum((value for _, value in pollen), Fraction())
            if denominator <= 0:
                raise ValueError("Spatial atom has no pollen support")
            probabilities = tuple(value / denominator for _, value in pollen)
            verified_axis = True
        elif status not in ("refused", "not_run"):
            raise ValueError("Unknown spatial atom disposition")
        reason = row.get("reason_code")
        if reason is not None and (type(reason) is not str or not reason):
            raise ValueError("Spatial atom refusal reason differs")
        if (status == "success") != (reason is None):
            raise ValueError("Spatial atom status and refusal reason differ")
        atoms.append(PollenAtom(atom_id, weight, probabilities, atom_sha))
        identities.append(
            SpatialAtomIdentity(
                atom_id, atom_sha, evidence_sha, prediction_id, status, reason
            )
        )
    mixture = finite_counting_mixture(
        taxa, tuple(atoms), effort=effort, effort_evidence_sha256=effort_evidence_sha256
    )
    return SpatialCounting(
        expected_result_sha256,
        law_identity,
        support,
        verified_axis,
        tuple(identities),
        mixture,
    )
