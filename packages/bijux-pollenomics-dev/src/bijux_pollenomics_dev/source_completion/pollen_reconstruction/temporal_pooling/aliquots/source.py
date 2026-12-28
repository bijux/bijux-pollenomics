"""Admit only reconciled native aliquots under the retained chronology contract."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import runpy
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from ....swedish_recent_ages.authorized_claims import same_native_value
from ....swedish_source_use.purposes import TEMPORAL_POOLING
from ...observed_profiles.chronology_access import collect_profile_inputs

DOMAIN = Path("reports/science/swedish-native-chronology-contrast")
CONTRACT = {
    "qualify.py": "4d06db4ce402507800deed94b91cebc0f929e66ae8d8c8f0239014267e65b779",
    "source-custody.json": "108ac1c7483501df7e3eb5261ca776b20f3cb98b3dcd2911474c1e4431ea1531",
    "protocol.json": "0a946428c5bbe139e3f58d38d5977b0597c56f302b02fde84ac6c41b42d9d503",
}
AXIS = ("Betula", "Poaceae")


@dataclass(frozen=True)
class InputRows:
    """Keep the complete window and sample populations with their authority."""

    windows: list[dict[str, Any]]
    samples: list[dict[str, Any]]
    identity: dict[str, Any]


@dataclass(frozen=True)
class SourceRequest:
    """Authority inputs for the existing Swedish temporal-pooling source review."""

    raw: Path
    relational: Path
    register: Path
    register_sha256: str
    retained_screen: Path
    policy: Path
    capture_receipt: Path
    capture_sha256: str
    responses: Path
    historical_records: Path | None


def _pinned(path: Path, expected: str) -> bytes:
    data = read_regular_file(path, max_bytes=16 * 1024 * 1024)
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Pooling source bytes differ: {path.name}")
    return data


def _index(rows: Iterable[dict[str, Any]], key: str) -> dict[Any, dict[str, Any]]:
    result: dict[Any, dict[str, Any]] = {}
    for row in rows:
        if row[key] in result:
            raise ValueError(f"Pooling source identity repeats: {key}")
        result[row[key]] = row
    return result


def _native_count(rows: list[dict[str, Any]], frozen: dict[str, Any], name: str) -> int:
    matches = [row for row in rows if row["source_reported_name"] == name]
    if len(matches) != 1:
        raise ValueError("Literal native pollen count is missing or ambiguous")
    datum = matches[0]
    value = frozen["count"]
    if (
        type(value) is not int
        or value < 0
        or datum["exact_integer"] != str(value)
        or datum["source_taxon_id"] != frozen["native_taxon_id"]
        or json.loads(datum["native_source_locator"])["datum"]
        != frozen["native_datum_ordinal"]
    ):
        raise ValueError("Pinned literal count differs from the native datum")
    return value


def _sample_rows(
    profile: dict[str, Any],
    migration: dict[str, Any],
    frozen: dict[str, Any],
    ledger: dict[str, Any],
    denominator: dict[str, Any],
    counts: list[dict[str, Any]],
    claims: list[dict[str, Any]],
) -> Iterable[dict[str, Any]]:
    dataset, core = profile["native_dataset_id"], profile["native_collection_unit_id"]
    sample = frozen["native_sample_id"]
    unit = frozen["native_analysis_unit_id"]
    support = json.loads(ledger["source_sample_support"])
    if (
        support["analysisunitid"].get("value") != unit
        or not same_native_value(support["depth"].get("value"), frozen["source_depth"])
        or migration["native_analysis_unit_id"] != unit
        or ledger["dataset_id"] != f"neotoma:dataset:{dataset}"
        or ledger["collection_unit_id"] != f"neotoma:collection-unit:{core}"
        or ledger["source_use_status"] != "permitted"
        or ledger["source_owner_disposition"] != "accepted"
        or ledger["terrestrial_denominator_status"]
        != "unresolved_source_decision_required"
    ):
        raise ValueError(
            "Current count balance does not admit the pinned native aliquot"
        )
    for chronology in (
        profile["reference_chronology_id"],
        profile["alternative_chronology_id"],
    ):
        old = migration["chronology_sides"][str(chronology)]
        age, window, refusal = old["source_age"], old["window_index"], old["refusal"]
        claim_id = None
        if age is not None:
            matches = [
                claim
                for claim in claims
                if claim["chronology_id"] == f"neotoma:chronology:{core}:{chronology}"
            ]
            if len(matches) != 1 or any(
                not same_native_value(matches[0]["source_payload"].get(a), age[b])
                for a, b in (
                    ("age", "source_point_age"),
                    ("ageolder", "source_older_age"),
                    ("ageyounger", "source_younger_age"),
                    ("agetype", "source_age_type"),
                )
            ):
                raise ValueError(
                    "Pinned point chronology differs from the native age owner"
                )
            claim_id = matches[0]["chronology_claim_id"]
        count_b, count_p = (
            (None, None)
            if refusal
            else tuple(
                _native_count(
                    counts, frozen["strict_unique_literal_parameter_counts"][name], name
                )
                for name in AXIS
            )
        )
        yield {
            "dataset_id": dataset,
            "collection_unit_id": core,
            "sample_id": sample,
            "analysis_unit_id": unit,
            "chronology_id": chronology,
            "chronology_claim_id": claim_id,
            "window_index": window,
            "source_age_cal_bp": None if age is None else str(age["source_point_age"]),
            "betula_nisp": count_b,
            "poaceae_nisp": count_p,
            "status": refusal or "included_literal_panel",
            "source_use_status": ledger["source_use_status"],
            "terrestrial_denominator_status": denominator["denominator_admission"],
            "source_count_method_status": denominator[
                "primary_supplementary_relationship"
            ],
        }


def read_inputs(repository: Path, archive: Path, request: SourceRequest) -> InputRows:
    """Join frozen memberships to live, purpose-bound counts and chronology decisions."""
    domain = repository / DOMAIN
    pinned = {name: _pinned(domain / name, digest) for name, digest in CONTRACT.items()}
    qualify = runpy.run_path(str(domain / "qualify.py"))["qualify"]
    report, private = qualify(archive)
    custody = json.loads(pinned["source-custody.json"])
    if report["source_custody"] != custody or tuple(report["literal_panel"]) != AXIS:
        raise ValueError("Retained chronology contract differs")
    profiles = _index(report["pairs"], "native_dataset_id")
    if len({p["native_collection_unit_id"] for p in profiles.values()}) != len(
        profiles
    ):
        raise ValueError("Separate named physical core owners are required")
    counts, ages = collect_profile_inputs(
        request.raw,
        request.relational,
        request.register,
        request.register_sha256,
        request.retained_screen,
        policy=request.policy,
        capture_receipt=request.capture_receipt,
        trusted_capture_sha256=request.capture_sha256,
        public_responses=request.responses,
        historical_records=request.historical_records,
        purpose=TEMPORAL_POOLING,
    )
    owner_ids = {f"neotoma:dataset:{did}" for did in profiles}
    ledger = _index(
        (row for row in counts["samples"] if row["dataset_id"] in owner_ids),
        "sample_id",
    )
    denominator = _index(counts["denominator_constraints"], "dataset_id")
    numeric: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in counts["observations"]:
        if (
            row["dataset_id"] in owner_ids
            and row["source_reported_name"] in AXIS
            and row["source_unit"] == "NISP"
            and row["source_element_type"] == "pollen"
        ):
            numeric[row["sample_id"]].append(row)
    samples: list[dict[str, Any]] = []
    provenance = {}
    for did, profile in profiles.items():
        dataset_id = f"neotoma:dataset:{did}"
        if (
            dataset_id not in counts["source_use"]["permitted"]
            or dataset_id not in ages["authorities"]
        ):
            raise ValueError("A source-use refusal blocks this frozen pooling study")
        name = f"dataset-{did}-sample-eligibility.json"
        frozen = _index(
            json.loads(_pinned(archive / name, custody[name]["sha256"])),
            "native_sample_id",
        )
        if {f"neotoma:sample:{sid}" for sid in frozen} != {
            sid for sid, row in ledger.items() if row["dataset_id"] == dataset_id
        }:
            raise ValueError("Native sample population differs from frozen eligibility")
        rule = denominator[dataset_id]
        if (
            rule["denominator_admission"] != "not_admitted"
            or rule["original_terrestrial_sum"]
        ):
            raise ValueError(
                "This pooling contract preserves unresolved terrestrial sums"
            )
        provenance[dataset_id] = {
            "attribution": rule["source_attribution"],
            "counts": counts["source_use"]["permitted"][dataset_id],
            "chronology": ages["authorities"][dataset_id],
        }
        for migration in private["sample_migrations"]:
            if migration["native_dataset_id"] == did:
                sid = migration["native_sample_id"]
                owner = f"neotoma:sample:{sid}"
                samples.extend(
                    _sample_rows(
                        profile,
                        migration,
                        frozen[sid],
                        ledger[owner],
                        rule,
                        numeric[owner],
                        ages["ages"][owner],
                    )
                )
    for name, digest in CONTRACT.items():
        _pinned(domain / name, digest)
    return InputRows(
        report["window_rows"],
        samples,
        {
            "chronology_reader_sha256": CONTRACT["qualify.py"],
            "chronology_custody_sha256": CONTRACT["source-custody.json"],
            "chronology_protocol_sha256": CONTRACT["protocol.json"],
            "chronology_peers": custody,
            "source_use_purpose": TEMPORAL_POOLING,
            "source_authorities": provenance,
            "capture_receipt_sha256": counts["source_use"]["capture_receipt_sha256"],
            "register_sha256": counts["register_sha256"],
            "retained_screen_sha256": counts["retained_screen_sha256"],
            "raw_source_snapshot_id": counts["source_snapshot_id"],
        },
    )
