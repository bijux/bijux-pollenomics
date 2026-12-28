"""Open exact Bussjösjön native observations under their private review authority."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, TypedDict

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)

from ...swedish_source_use.neotoma_chronology import materialize_public_chronology
from ...swedish_source_use.neotoma_public import materialize_public_observations
from ...swedish_source_use.purposes import OBSERVED_PROFILES
from ..bokesjon_pilot.window_checks import point_ownership, represented_age
from ..swedish_static_basin.sources import pollen_counts

DATASET = 53995
SITE = 28869
UNIT = 39238
MODEL = 38418
_AGE_TYPE = "Calibrated radiocarbon years BP"


@dataclass(frozen=True)
class Inputs:
    """Retained native snapshot, policy, capture and actual public response."""

    raw_root: Path
    normalized_root: Path
    policy: Path
    capture: Path
    trusted_capture_sha256: str
    response: Path
    reviewer_records: Sequence[DecisionRecord] = ()
    reviewer_context: Mapping[str, str] | None = None
    verify_reviewer: DecisionVerifier | None = None


class _SourceUseArguments(TypedDict):
    policy_bytes: bytes
    capture_receipt_bytes: bytes
    trusted_capture_sha256: str
    public_responses: Mapping[int, bytes]
    reviewer_records: Sequence[DecisionRecord]
    reviewer_context: Mapping[str, str] | None
    verify_reviewer: DecisionVerifier | None
    purpose: str


@dataclass(frozen=True)
class NativeSource:
    """Private known observations and independent authority for their age context."""

    owners: list[dict[str, Any]]
    authority: dict[str, Any]


def project_owners(
    counts: Mapping[int, list[Any]], chronology: dict[str, Any]
) -> list[dict[str, Any]]:
    """Preserve every source owner, including a refused or out-of-range point."""
    if (
        chronology["dataset_id"],
        chronology["site_id"],
        chronology["collection_unit_id"],
    ) != (DATASET, SITE, UNIT):
        raise ValueError("Bussjösjön native hierarchy differs")
    ages, support = chronology["sample_ages"], chronology["sample_support"]
    if set(ages) != set(support) or set(ages) != {str(sample) for sample in counts}:
        raise ValueError("Native pollen and sample chronology owner rosters differ")
    catalogue = chronology["chronologies"]["value"]
    models = [
        row["chronology"]
        for row in catalogue
        if row["chronology"]["chronologyid"] == MODEL
    ]
    if len(models) != 1 or models[0]["chronology"]["modelagetype"] != _AGE_TYPE:
        raise ValueError("Bussjösjön declared chronology differs")
    owners = []
    for native_id, datum in sorted(counts.items()):
        key = str(native_id)
        claims = [
            age for age in ages[key]["value"] or [] if age.get("chronologyid") == MODEL
        ]
        age = (
            claims[0]
            if len(claims) == 1 and claims[0].get("agetype") == _AGE_TYPE
            else {}
        )
        point = represented_age(age.get("age"))
        state, window = point_ownership(point)
        source_support = support[key]
        count = pollen_counts(
            {
                "sampleid": native_id,
                "datum": datum,
                "ages": [],
                "analysisunitid": source_support["analysisunitid"]["value"],
                "depth": source_support["depth"]["value"],
            }
        )
        owners.append(
            {
                "sample_id": native_id,
                "analysis_unit_id": count["analysis_unit_id"],
                "point_cal_bp1950": str(age["age"]) if point is not None else None,
                "point_state": state,
                "window_id": window,
                "bounds_reported": age.get("ageyounger") is not None
                and age.get("ageolder") is not None,
                "counts": count["counts"],
                "literal_cells": count["datum_rows"],
                "reported_nisp": count["reported_all_pollen_NISP_sum"],
            }
        )
    return owners


def read(inputs: Inputs) -> NativeSource:
    """Revalidate joint identity and reuse only observation-profile permissions."""
    evidence = read_neotoma_evidence(inputs.raw_root, inputs.normalized_root)
    common: _SourceUseArguments = {
        "policy_bytes": read_regular_file(inputs.policy, max_bytes=2 * 1024 * 1024),
        "capture_receipt_bytes": read_regular_file(
            inputs.capture, max_bytes=2 * 1024 * 1024
        ),
        "trusted_capture_sha256": inputs.trusted_capture_sha256,
        "public_responses": {
            DATASET: read_regular_file(inputs.response, max_bytes=16 * 1024 * 1024)
        },
        "reviewer_records": inputs.reviewer_records,
        "reviewer_context": inputs.reviewer_context,
        "verify_reviewer": inputs.verify_reviewer,
        "purpose": OBSERVED_PROFILES,
    }
    counts, refused = materialize_public_observations(evidence, (DATASET,), **common)
    if refused or set(counts) != {DATASET}:
        raise ValueError(
            "Bussjösjön native counts are not qualified for private review"
        )
    sample_counts = counts[DATASET].value
    ages, refused = materialize_public_chronology(
        evidence, {DATASET: tuple(sorted(sample_counts))}, **common
    )
    if refused or set(ages) != {DATASET}:
        raise ValueError(
            "Bussjösjön native chronology is not qualified for private review"
        )
    if counts[DATASET].plan.sources != ages[DATASET].plan.sources:
        raise ValueError("Native count and chronology source identities differ")
    return NativeSource(
        project_owners(sample_counts, ages[DATASET].value),
        {
            "purpose": OBSERVED_PROFILES,
            "source": asdict(counts[DATASET].plan.sources[0]),
            "counts": [asdict(grant) for grant in counts[DATASET].authorities],
            "chronology": [asdict(grant) for grant in ages[DATASET].authorities],
            "attribution": "Neotoma Paleoecology Database / European Pollen Database, Joachim Regnéll. Dataset 53995, DOI 10.21233/PQFT-GY26 and 10.21233/mhqn-eq25. CC BY 4.0; internal review only.",
        },
    )
