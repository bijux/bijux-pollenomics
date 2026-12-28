"""Bind exact raw numeric spellings to native sample and observation occurrences."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from hashlib import sha256
import json
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import (
    digest,
    optional_source_id,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.collection.sources.neotoma.source_ownership.native_dataset import (
    native_dataset,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from .measurements import NumberToken


def native_occurrences(
    sample_id: str, data: list[dict[str, Any]]
) -> Iterator[tuple[str, str, dict[str, Any]]]:
    """Use the relational observation namespace and preserve repeated payloads."""
    owner = sample_id.removeprefix("neotoma:sample:")
    ordinals: Counter[str] = Counter()
    for datum in data:
        payload_digest = digest(datum)
        ordinals[payload_digest] += 1
        yield (
            f"neotoma:observation:{owner}:{payload_digest[:20]}:{ordinals[payload_digest]}",
            payload_digest,
            datum,
        )


def native_tokens(
    evidence: NeotomaEvidence, selected: dict[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Read byte-verified source parts; never match merely by total or position."""
    output: dict[str, dict[str, Any]] = {}
    found: set[str] = set()
    for name, expected in evidence.raw_files:
        if not name.startswith("part-") or not name.endswith(".json"):
            continue
        raw = read_regular_file(evidence.raw_root / name, max_bytes=128 * 1024 * 1024)
        if sha256(raw).hexdigest() != expected:
            raise ValueError("Raw part changed during numeric token capture")
        ordinary = json.loads(raw)
        precise = json.loads(raw, parse_int=NumberToken, parse_float=NumberToken)
        for row_index, (entry, token_entry) in enumerate(
            zip(ordinary["rows"], precise["rows"], strict=True)
        ):
            site = entry["site"]
            dataset = native_dataset(site)
            token_dataset = native_dataset(token_entry["site"])
            if not isinstance(dataset, dict) or not isinstance(token_dataset, dict):
                raise ValueError("Native dataset is missing")
            unit = site["collectionunit"]
            for sample_index, (sample, token_sample) in enumerate(
                zip(dataset["samples"], token_dataset["samples"], strict=True)
            ):
                sample_id = (
                    f"neotoma:sample:{optional_source_id(sample.get('sampleid'))}"
                )
                if sample_id not in selected:
                    continue
                if sample_id in found:
                    raise ValueError("Native registered sample is repeated")
                found.add(sample_id)
                owner = selected[sample_id]
                for field, prefix, value in (
                    ("dataset_id", "dataset", dataset.get("datasetid")),
                    ("site_id", "site", site.get("siteid")),
                    (
                        "collection_unit_id",
                        "collection-unit",
                        unit.get("collectionunitid"),
                    ),
                ):
                    identifier = optional_source_id(value)
                    if (
                        identifier is None
                        or owner[field] != f"neotoma:{prefix}:{identifier}"
                    ):
                        raise ValueError(
                            "Native sample differs from the registered owner"
                        )
                data = sample.get("datum", [])
                token_data = token_sample.get("datum", [])
                if not isinstance(data, list) or not isinstance(token_data, list):
                    raise ValueError("Native observations are not an array")
                for datum_index, (occurrence, token_datum) in enumerate(
                    zip(native_occurrences(sample_id, data), token_data, strict=True)
                ):
                    identity, payload_digest, _ = occurrence
                    if identity in output:
                        raise ValueError("Native observation occurrence collides")
                    output[identity] = {
                        "sample_id": sample_id,
                        "dataset_id": owner["dataset_id"],
                        "collection_unit_id": owner["collection_unit_id"],
                        "site_id": owner["site_id"],
                        "payload_digest": payload_digest,
                        "numeric_token": token_datum.get("value"),
                        "value_present": "value" in token_datum,
                        "locator": {
                            "part": name,
                            "row": row_index,
                            "sample": sample_index,
                            "datum": datum_index,
                        },
                    }
    if found != selected.keys():
        raise ValueError("Native source does not cover every registered sample")
    return output


def observation_token(
    row: dict[str, Any], native: dict[str, dict[str, Any]], seen: set[str]
) -> dict[str, Any]:
    """Require exact native occurrence content and all owner keys before accounting."""
    identity = row["observation_id"]
    token = native.get(identity)
    if (
        token is None
        or identity in seen
        or token["payload_digest"] != digest(row["source_payload"])
    ):
        raise ValueError("Source observation differs from the native occurrence ledger")
    if any(
        row[key] != token[key]
        for key in ("sample_id", "dataset_id", "collection_unit_id", "site_id")
    ):
        raise ValueError("Native observation owner differs from its source projection")
    seen.add(identity)
    return token
