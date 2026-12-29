"""Bind the reviewed Storasjö responses, licences and existing source products."""

from __future__ import annotations

from dataclasses import dataclass
from email.parser import BytesHeaderParser
from email.utils import parsedate_to_datetime
import gzip
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.capture.resources.frozen import (
    parse_neotoma_frozen_snapshot,
)
from bijux_pollenomics.collection.sources.neotoma.capture.resources.models import (
    NeotomaResourceSpec,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from ...swedish_source_use.historical_neotoma import (
    REVIEWED_DATACITE,
    assess_historical_license,
)
from ...swedish_source_use.neotoma_json import decode_neotoma_source

SITE = 28874
UNIT = 39243
DATASETS = (54004, 54005)
HOLDOUT = Path("docs/report/regions/nordic/swedish-neotoma-holdout")
LEGACY_ARCHIVE_MANIFEST = Path(
    "data/neotoma/raw/neotoma_pollen_dataset_downloads/manifest.json"
)
LEGACY_ARCHIVE_MANIFEST_SHA = (
    "248dc5c1a8aedc441484f2c0a5d4bc54317329aa4fb96f4a3a16f8cec80c947d"
)
REPEAT_REVIEW_SHA = "4f40fef55fb48dff8824ad4be476a4fe3f7b253af9d08cbca9a0f170ff3a3e44"
REGISTRY_READBACK_SHA = (
    "2c83ee7efbc741ebace5868d343fcffab50e15719949159270fab44eeb67ab96"
)
VERSION_RELATIONS = frozenset(
    {
        "IsNewVersionOf",
        "IsPreviousVersionOf",
        "IsVersionOf",
        "HasVersion",
        "Obsoletes",
        "IsObsoletedBy",
    }
)
REGISTRY_HEADER_PINS = {
    "39xj-8455": "608015e0fda86a4088a4a87ab722125ac7847be1863a18d65acd88e2240c1f3e",
    "4s4m-zy81": "d18a5b59e11ed3865d74e62f1e5af72057628a75293f6e140d0d08c9ac2589fb",
    "m6hp-ef52": "b81ba63019ecf69caa4626ff2fc24dca7c763c7588017ea4895bc74900116b62",
    "szvg-s812": "29762f4ff84e1f261d79622455dfbc9f869f19a569d1550037296298cc0ad69a",
}
EMPTY_SHA = "d03c69384b381b33eebcf23efb790306d581e65dbe81f2d719a4f2cdaaa776bc"

# Keep the headers separate: the four identical empty bodies do not identify a request.
RESPONSE_PINS = {
    ("downloads", 54004): (
        EMPTY_SHA,
        "503ca6231a58fa14041b7e649a4ccdc67909d9ad273b3ed8d0f8480cbd5b1ea1",
    ),
    ("downloads", 54005): (
        EMPTY_SHA,
        "11042d7336e5384c9649881e3395ddbf1e1bcf9a2e53993cf866eab3cc2a7cca",
    ),
    ("chronologies", 54004): (
        EMPTY_SHA,
        "abf290a4d728b80cb7ff5dd212f892c77646b5825066479b1ce0f09a6edb7761",
    ),
    ("chronologies", 54005): (
        EMPTY_SHA,
        "6682a8cc711cce39e0d87b322e5bd919ed1198c827fa365c848a68dfae69f14d",
    ),
    ("frozen", 54004): (
        "cf24011532e3b2a573674a940eecbe6c702849a14047aa2ff63bb1601150a127",
        "040f5f609e11ca56050a2e0f8107f97f3e45366dd18f1e8eb01aefb3e5dc4f99",
    ),
    ("frozen", 54005): (
        "8dd967ced208c407c28bf760b1b8445302e9a0d8f0af723b3434043b4b96c9c5",
        "b104eee70282cb77ae546e8e4c02871e923fc3edcbb04157b6174e4b8f18c4eb",
    ),
}
HOLDOUT_PINS = {
    "parallel-dataset-review.json": "d07b1e731dbf568179f73b3c4c4b295d8941d2157a479ece6a3d8088ce915da1",
    "input-manifest.json": "752d43a47cbbc6cdde39b2625595c4bf939047649c09cae239449baf59b1994f",
    "protocol.json": "d33a453d047e19afd6206c69191ea5f5d4193f5b13d6fcb341d5a071b84e3053",
    "inputs/metadata-SE.json.gz": "061003889b07f4cad3db40484c217a2ef26a418ab92b80570f28e852d67b6913",
}


@dataclass(frozen=True)
class SourceEvidence:
    """One closed review population and its separately identified source epochs."""

    responses: list[dict[str, Any]]
    frozen: dict[int, dict[str, Any]]
    historical_licences: dict[int, tuple[dict[str, Any], ...]]
    registry_readback: dict[str, Any]
    legacy_archive: dict[str, Any]
    repeat_review: dict[str, Any]
    holdout: dict[str, Any]


def _reviewed(path: Path, sha256_pin: str) -> bytes:
    raw = read_regular_file(path, max_bytes=8_000_000)
    if sha256(raw).hexdigest() != sha256_pin:
        raise ValueError(
            f"Storasjö source changed; reopen the repeat decision: {path.name}"
        )
    return raw


def _http_date(raw: bytes) -> str:
    status, _, header_fields = raw.partition(b"\r\n")
    headers = BytesHeaderParser().parsebytes(header_fields)
    dates = headers.get_all("Date", [])
    if (
        status.split()[:2] not in ([b"HTTP/1.1", b"200"], [b"HTTP/2", b"200"])
        or len(dates) != 1
    ):
        raise ValueError("A reviewed successful response requires one HTTP date")
    return parsedate_to_datetime(dates[0]).isoformat()


def _endpoint(kind: str, owner: int) -> str:
    if kind == "chronologies":
        return f"datasets/{owner}/chronologies"
    return f"{kind}/{owner}"


def _captured(
    responses: Path,
) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]]]:
    receipts = []
    frozen = {}
    for (kind, owner), (body_pin, header_pin) in RESPONSE_PINS.items():
        name = f"{kind}-{owner}"
        header = _reviewed(responses / f"{name}.headers", header_pin)
        raw = _reviewed(responses / f"{name}.json", body_pin)
        payload = decode_neotoma_source(raw)
        expected_rows = 1 if kind == "frozen" else 0
        if (
            payload.get("status") != "success"
            or not isinstance(payload.get("data"), list)
            or len(payload["data"]) != expected_rows
        ):
            raise ValueError(
                "Storasjö endpoint result changed; reopen the repeat decision"
            )
        receipt = {
            "dataset_id": owner,
            "endpoint": _endpoint(kind, owner),
            "epoch": "provider_frozen" if kind == "frozen" else "live_at_retrieval",
            "http_date": _http_date(header),
            "http_status": 200,
            "body_sha256": body_pin,
            "header_sha256": header_pin,
            "data_rows": expected_rows,
        }
        if kind == "frozen":
            spec = NeotomaResourceSpec(
                owner,
                SITE,
                UNIT,
                "pollen",
                None,
                "development_resource_discovery",
                body_pin,
                "/data/0/download/data/site/dataset",
            )
            snapshot = parse_neotoma_frozen_snapshot(
                spec, raw, expected_body_sha256=body_pin
            )
            receipt["snapshot_database"] = snapshot.native.dataset["database"]
            receipt["current_binding"] = "current_source_unavailable"
            frozen[owner] = payload["data"][0]["download"]
        receipts.append(receipt)
    return receipts, frozen


def _licences(
    licence_root: Path, repeat_review: dict[str, Any], declared_source_date: str
) -> dict[int, tuple[dict[str, Any], ...]]:
    records = {}
    for owner in DATASETS:
        qualification = repeat_review["source_use"]["source_qualifications"][
            f"neotoma:dataset:{owner}"
        ]
        reviewed = qualification["historical_license_records"]
        pinned = REVIEWED_DATACITE[owner]
        raw = tuple(
            _reviewed(licence_root / f"datacite-{owner}-{index}.json", pin)
            for index, (_, pin) in enumerate(pinned)
        )
        qualified = assess_historical_license(
            owner,
            [record["doi"] for record in reviewed],
            (raw[0], raw[1]),
            declared_source_date=declared_source_date,
        )
        if (
            qualification["license_basis"] != "reviewed_dated_historical_doi_licence"
            or qualification["retained_payload_version"] != "not_provided_by_source"
        ):
            raise ValueError("Storasjö historical licence and payload scope differ")
        records[owner] = tuple(
            {
                **record,
                "original_capture_http_date": None,
                "registry_relations": json.loads(body)["data"]["attributes"][
                    "relatedIdentifiers"
                ],
            }
            for record, body in zip(qualified.records, raw, strict=True)
        )
    return records


def _registry_readback(
    directory: Path, historical: dict[int, tuple[dict[str, Any], ...]]
) -> dict[str, Any]:
    receipt = decode_neotoma_source(
        _reviewed(directory / "receipt.json", REGISTRY_READBACK_SHA)
    )
    current = {row["doi"]: row for row in receipt["records"]}
    qualified = {
        record["doi"]: (owner, record)
        for owner, records in historical.items()
        for record in records
    }
    if len(current) != len(receipt["records"]) or current.keys() != qualified.keys():
        raise ValueError("Storasjö registry readback population differs")
    result = []
    for doi, (owner, prior) in qualified.items():
        suffix = doi.removeprefix("10.21233/")
        header = _reviewed(
            directory / f"{suffix}.headers", REGISTRY_HEADER_PINS[suffix]
        )
        body = _reviewed(directory / f"{suffix}.json", prior["metadata_sha256"])
        row = current[doi]
        observed = _http_date(header)
        if (
            row["sha256"] != prior["metadata_sha256"]
            or row["bytes"] != len(body)
            or row["source"] != prior["metadata_url"]
            or row["source_urls"] != prior["native_dataset_url"]
            or row["version"] != prior["version"]
            or row["version_relations"]
            != [
                relation
                for relation in prior["registry_relations"]
                if relation["relationType"] in VERSION_RELATIONS
            ]
            or parsedate_to_datetime(row["response_http_date"]).isoformat() != observed
        ):
            raise ValueError(
                "Storasjö registry readback does not match the exact owner record"
            )
        result.append(
            {
                "source_dataset_id": owner,
                "doi": doi,
                "http_date": observed,
                "metadata_sha256": prior["metadata_sha256"],
                "header_sha256": REGISTRY_HEADER_PINS[suffix],
                "matches_historical_registry_body": True,
                "version_relations": row["version_relations"],
            }
        )
    return {
        "receipt_sha256": REGISTRY_READBACK_SHA,
        "retrieved_at": receipt["registered_metadata_observed_at"],
        "records": result,
        "scope": "DOI registry metadata only; no observation, chronology, source version equivalence or permission transfer",
    }


def _legacy_archive(repository: Path, repeat_review: dict[str, Any]) -> dict[str, Any]:
    raw = _reviewed(repository / LEGACY_ARCHIVE_MANIFEST, LEGACY_ARCHIVE_MANIFEST_SHA)
    manifest = decode_neotoma_source(raw)
    parts = [
        part["filename"]
        for part in manifest["parts"]
        if set(DATASETS) <= set(part["downloaded_dataset_ids"])
    ]
    if len(parts) != 1:
        raise ValueError(
            "Reviewed historical archive no longer identifies both Storasjö owners"
        )
    inputs = {
        row["path"]: row["sha256"]
        for row in repeat_review["native_inputs"]
        if row["authority"] == "raw"
    }
    if (
        inputs.get("manifest.json") != LEGACY_ARCHIVE_MANIFEST_SHA
        or parts[0] not in inputs
    ):
        raise ValueError("Storasjö archive and repeat-review authority differ")
    return {
        "manifest_sha256": LEGACY_ARCHIVE_MANIFEST_SHA,
        "manifest_generated_on": manifest["generated_on"],
        "native_archive_part": parts[0],
        "native_archive_part_sha256_from_repeat_review": inputs[parts[0]],
        "original_http_acquisition": "unverified",
        "provider_payload_version": "unreported",
    }


def read_sources(
    repository: Path,
    responses: Path,
    licence_root: Path,
    repeat_review_path: Path,
    registry_readback: Path,
) -> SourceEvidence:
    """Open reviewed inputs before source comparisons, without granting reuse."""
    receipts, frozen = _captured(responses)
    repeat_review = decode_neotoma_source(
        _reviewed(repeat_review_path, REPEAT_REVIEW_SHA)
    )
    legacy = _legacy_archive(repository, repeat_review)
    historic = _licences(licence_root, repeat_review, legacy["manifest_generated_on"])
    registry = _registry_readback(registry_readback, historic)
    holdout = {}
    for name, pin in HOLDOUT_PINS.items():
        raw = _reviewed(repository / HOLDOUT / name, pin)
        holdout[name] = decode_neotoma_source(
            gzip.decompress(raw) if name.endswith(".gz") else raw
        )
    return SourceEvidence(
        receipts, frozen, historic, registry, legacy, repeat_review, holdout
    )
