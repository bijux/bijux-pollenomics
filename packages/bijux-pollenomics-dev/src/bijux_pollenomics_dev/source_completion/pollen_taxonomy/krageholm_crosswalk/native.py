"""Select native occurrences from the existing purpose-bound count balance."""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.chronology.source_support import (
    _unit_contradiction,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from ...pollen_count_balance.source import collect
from ...swedish_source_use.neotoma_json import decode_neotoma_source
from ...swedish_source_use.purposes import CEREAL_SOURCE_CROSSWALK
from .contracts import PROFILES, Channel, Profile

AUTHOR_LEDGER = Path(
    "docs/report/source-relations/neotoma/author-taxonomy-candidates/report.json"
)
AUTHOR_SHA256 = "5727ed9f735436aa6c806368be0bf1f39402c4f84575cb94562e8c879b6bb057"


@dataclass(frozen=True)
class CountRequest:
    """The independent native authority inputs required by count balance."""

    raw: Path
    relational: Path
    register: Path
    register_sha256: str
    screen: Path
    policy: Path
    capture: Path
    capture_sha256: str
    responses: Path
    historical_records: Path | None


@dataclass(frozen=True)
class NativeSample:
    """An exact guarded sample owner and its reported chemical counts."""

    sample_id: str
    analysis_unit_id: int
    depth_cm: Decimal
    analyst: str
    cells: dict[int, dict[str, Any]]
    terrestrial_sum_status: str


@dataclass(frozen=True)
class NativeProfile:
    """The native owner census and source-use record for one archived profile."""

    samples: tuple[NativeSample, ...]
    authority: dict[str, Any]


def author_baseline(repository: Path) -> dict[int, str | None]:
    """Retain the frozen literal author comparison without changing its decisions."""
    raw = read_regular_file(repository / AUTHOR_LEDGER, max_bytes=8 * 1024 * 1024)
    if sha256(raw).hexdigest() != AUTHOR_SHA256:
        raise ValueError(
            "Literal author-taxonomy baseline differs from its retained pin"
        )
    expected = {
        channel.taxon_id: channel.native_name
        for profile in PROFILES
        for channel in profile.channels
    }
    selected: dict[int, str | None] = {}
    for row in json.loads(raw)["rows"]:
        taxon = row["source_native_id"]
        if (
            taxon not in expected
            or row["source_reported_name"] != expected[taxon]
            or row["source_unit"] != "NISP"
        ):
            continue
        if (
            taxon in selected
            or row["review_state"] != "needs_discussion"
            or row["scientific_admission_allowed"] is not False
        ):
            raise ValueError(
                "Literal author baseline could no longer be compared unchanged"
            )
        selected[taxon] = row["author_lookup_target"]
    if selected.keys() != expected.keys():
        raise ValueError("The literal author baseline lacks a reviewed native channel")
    return selected


def native_cell(
    row: dict[str, Any], channel: Channel, sample_id: str
) -> dict[str, Any]:
    """Authenticate the actual native row's identity before reading its count."""
    if (
        row["sample_id"] != sample_id
        or row["source_taxon_id"] != channel.taxon_id
        or row["source_reported_name"] != channel.native_name
        or row["source_use_status"] != "permitted"
        or row["source_element"] != "pollen"
        or row["source_element_type"] != "pollen"
        or row["source_unit"] != "NISP"
        or row["reader_count_status"] != "count_candidate"
        or not isinstance(row["exact_integer"], str)
        or not row["exact_integer"].isascii()
        or not row["exact_integer"].isdecimal()
        or not isinstance(row["variable_id"], str)
        or not row["variable_id"]
    ):
        raise ValueError("Native pollen variable, count unit or owner differs")
    locator = json.loads(row["native_source_locator"])
    if (
        set(locator) != {"part", "row", "sample", "datum"}
        or any(
            type(locator[key]) is not int or locator[key] < 0
            for key in ("row", "sample", "datum")
        )
        or not isinstance(locator["part"], str)
        or not row["observation_id"].startswith(
            f"neotoma:observation:{sample_id.split(':')[-1]}:"
        )
    ):
        raise ValueError("Native occurrence locator or observation owner differs")
    return {
        "native_count": int(row["exact_integer"]),
        "native_variable_id": row["variable_id"],
        "native_observation_id": row["observation_id"],
        "native_part": locator["part"],
        "native_row": locator["row"],
        "native_sample_ordinal": locator["sample"],
        "native_datum_ordinal": locator["datum"],
    }


def _analyst(envelope: dict[str, Any]) -> str:
    values = envelope["value"]
    if not envelope["present"] or len(values) != 1:
        raise ValueError("A single exact source analyst is required")
    return f"{values[0]['firstname']['value']} {values[0]['familyname']['value']}"


def _samples(source: dict[str, Any], profile: Profile) -> NativeProfile:
    did = f"neotoma:dataset:{profile.dataset_id}"
    uid = f"neotoma:collection-unit:{profile.collection_unit_id}"
    use = source["source_use"]
    if did not in use["permitted"] or did not in use["metadata_authorities"]:
        raise ValueError(
            f"Native count or metadata permission refused for {profile.handle}: {use['blocked'].get(did, 'metadata_use_unverified')}"
        )
    quality = use["source_qualifications"][did]
    if quality["retained_source_part_sha256"] != profile.native_part_sha256 or quality[
        "retained_native_owner"
    ] != {
        "site_id": 3204,
        "collection_unit_id": profile.collection_unit_id,
        "dataset_id": profile.dataset_id,
    }:
        raise ValueError(
            "Native collection owner or snapshot differs from the reviewed core"
        )
    constraints = [
        row for row in source["denominator_constraints"] if row["dataset_id"] == did
    ]
    if len(constraints) != 1:
        raise ValueError("Native denominator authority is missing or repeated")
    rule = constraints[0]
    dois = [
        value.get("doi") if isinstance(value, dict) else value
        for value in (rule["source_doi"] or [])
    ]
    if (
        rule["denominator_admission"] != "not_admitted"
        or rule["original_terrestrial_sum"] is not None
        or _analyst(rule["source_attribution"]) != profile.analyst
        or profile.native_doi not in dois
    ):
        raise ValueError(
            "Native analyst, edition or original denominator status differs"
        )
    channels = {row.taxon_id: row for row in profile.channels}
    observations: dict[str, dict[int, dict[str, Any]]] = defaultdict(dict)
    for row in source["observations"]:
        taxon = row["source_taxon_id"]
        if row["dataset_id"] != did or taxon not in channels:
            continue
        sid = row["sample_id"]
        if taxon in observations[sid] or row["collection_unit_id"] != uid:
            raise ValueError(
                "Repeated or foreign native variable cannot enter correspondence"
            )
        observations[sid][taxon] = native_cell(row, channels[taxon], sid)
    rows = []
    for row in source["samples"]:
        if row["dataset_id"] != did:
            continue
        sid = row["sample_id"]
        support = decode_neotoma_source(row["source_sample_support"].encode())
        units = {
            name: field["value"]
            for name, field in support.items()
            if name in {"depthunits", "depthunit", "depth_unit", "depth_units"}
            and field["present"]
        }
        depth, unit = support["depth"]["value"], support["analysisunitid"]["value"]
        analyst = _analyst(support["sampleanalyst"])
        if (
            row["collection_unit_id"] != uid
            or row["site_id"] != "neotoma:site:3204"
            or row["source_owner_disposition"] != "accepted"
            or row["source_use_status"] != "permitted"
            or analyst != profile.analyst
            or _unit_contradiction({"source_payload": units})
            or type(depth) not in {int, Decimal}
            or not Decimal(depth).is_finite()
            or type(unit) is not int
            or unit <= 0
        ):
            raise ValueError("Exact guarded native sample support differs")
        rows.append(
            NativeSample(
                sid,
                unit,
                Decimal(depth),
                analyst,
                observations.pop(sid, {}),
                row["terrestrial_denominator_status"],
            )
        )
    if (
        observations
        or len(rows) != profile.samples
        or len({row.sample_id for row in rows}) != profile.samples
        or len({row.analysis_unit_id for row in rows}) != profile.samples
    ):
        raise ValueError(
            "Complete and unique Krageholm sample and analysis-unit census required"
        )
    return NativeProfile(
        tuple(rows),
        {
            "count_authority": use["permitted"][did],
            "metadata_authorities": use["metadata_authorities"][did],
            "native_owner": quality,
            "source_attribution": rule["source_attribution"],
            "terrestrial_sum_status": rule["terrestrial_sum_status"],
        },
    )


def read_native(
    request: CountRequest,
) -> tuple[dict[str, NativeProfile], dict[str, Any]]:
    """Reopen the native count and metadata decisions under the exact private purpose."""
    counts = collect(
        request.raw,
        request.relational,
        request.register,
        request.register_sha256,
        request.screen,
        policy=request.policy,
        capture_receipt=request.capture,
        trusted_capture_sha256=request.capture_sha256,
        public_responses=request.responses,
        historical_records=request.historical_records,
        purpose=CEREAL_SOURCE_CROSSWALK,
    )
    if counts["source_use"]["purpose"] != CEREAL_SOURCE_CROSSWALK:
        raise ValueError("Fresh native count assessment has the wrong purpose")
    return {profile.handle: _samples(counts, profile) for profile in PROFILES}, {
        "snapshot": counts["source_snapshot_id"],
        "register_sha256": counts["register_sha256"],
        "screen_sha256": counts["retained_screen_sha256"],
        "capture_sha256": counts["source_use"]["capture_receipt_sha256"],
    }
