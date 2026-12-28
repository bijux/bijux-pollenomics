"""Reopen the retained Swedish response cases and their declared parameter edition."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics_dev.ci.rebuild_reports import InventoryEntry
from bijux_pollenomics_dev.ci.report_rebuild.ownership import DEFAULT_INVENTORY
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.swedish_parameter_transfer import (
    CAPTURE_PINS,
    FAMILY,
    validated_swedish_parameter_transfer_captures,
)

from ..landclim_parameters import PARAMETERS, parameter_vectors

REPORT = f"{FAMILY}/report.json"
REPORT_SHA256 = "580fc3271b85a3c67eb325db4bd4a57ce96d614b81d225c9dc62da5d880d2dcc"
PARAMETER_SHA256 = "32eac151566b41c186745dd077fabcddde06f64f9a3a2056699e88dbabd76d4d"
SOURCE_REFERENCE = "Poaceae"
TARGET_REFERENCE = "Betula"
CEREAL_PROXY = "Cerealia-t"
BUS_CASE = "large_grass_cereal_proxy_sparse_zero_hypothesis"


@dataclass(frozen=True)
class Transfer:
    """One exact, purpose-limited source case and its authenticated input identities."""

    case: dict[str, Any]
    input_identity: dict[str, Any]


def regular_bytes(path: Path) -> bytes:
    """Read an explicitly located regular source without following symlinks."""
    if path.absolute() != path.resolve() or not path.is_file():
        raise ValueError(f"Source is not a regular file: {path.name}")
    return path.read_bytes()


def checked_bytes(path: Path, expected: str) -> bytes:
    """Refuse a different source edition before decoding it."""
    body = regular_bytes(path)
    if sha256(body).hexdigest() != expected:
        raise ValueError(f"Source edition differs: {path.name}")
    return body


def read_transfer(repository: Path) -> Transfer:
    """Read only the historical transfer owner and the exact Swedish profile it supplies."""
    owners = json.loads(regular_bytes(repository / DEFAULT_INVENTORY))["owners"]
    inventory = {}
    for name in CAPTURE_PINS:
        body = regular_bytes(repository / name)
        digest = sha256(body).hexdigest()
        inventory[name] = InventoryEntry(name, "file", len(body), digest, digest)
    _, provenance = validated_swedish_parameter_transfer_captures(
        repository, inventory, owners
    )
    report = json.loads(
        checked_bytes(repository / REPORT, REPORT_SHA256), parse_float=Decimal
    )
    parameters = checked_bytes(repository / PARAMETERS, PARAMETER_SHA256)
    matches = [
        case
        for case in report["cases"]
        if case["core"] == "BUS" and case["scenario"] == BUS_CASE
    ]
    if len(matches) != 1:
        raise ValueError("Bussjösjön case owner is absent or ambiguous")
    case = matches[0]
    taxa = case["parameter_taxa"]
    ppe, sd, speed = parameter_vectors(parameters, taxa)
    vectors = ("parameter_ppe", "parameter_sd", "parameter_fall_speed_m_s")
    if any(
        values.tolist() != [float(value) for value in case[name]]
        for name, values in zip(vectors, (ppe, sd, speed), strict=True)
    ):
        raise ValueError(
            "Bussjösjön parameter axes differ from the literal source edition"
        )
    if (
        case["native_dataset_id"] != 53995
        or case["chronology_id"] != 38418
        or len(taxa) != 21
        or len(case["results"]) != 21
        or len(case["response"]) != 5
        or any(
            name not in taxa
            for name in (SOURCE_REFERENCE, TARGET_REFERENCE, CEREAL_PROXY)
        )
        or (ppe[taxa.index(SOURCE_REFERENCE)], sd[taxa.index(SOURCE_REFERENCE)])
        != (1, 0)
        or report["accepted_taxonomy_mapping_claimed"] is not False
        or report["raw_source_redistribution_authorized"] is not False
    ):
        raise ValueError("Bussjösjön reference authority or conditional scope differs")
    return Transfer(
        case,
        {
            "transfer_report": {"path": REPORT, "sha256": REPORT_SHA256},
            "parameters": {
                "path": str(PARAMETERS),
                "sha256": PARAMETER_SHA256,
                "edition": "PANGAEA.937075",
            },
            "retained_capture": provenance,
            "retained_source_mask_sha256": report[
                "local_actual_source_support_file_sha256"
            ],
        },
    )
