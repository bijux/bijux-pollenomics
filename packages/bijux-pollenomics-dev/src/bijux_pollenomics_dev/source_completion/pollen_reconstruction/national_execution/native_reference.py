"""Derive reference owners from captured native rows independently of the planner."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from ...swedish_source_use.neotoma_json import decode_neotoma_source


@dataclass(frozen=True, slots=True)
class NativeReference:
    """Native chains in a pinned scope, never physical-core or permission admission."""

    source_snapshot: str
    scope_sha256: str
    register_sha256: str
    sites: tuple[int, ...]
    units: tuple[tuple[int, int], ...]
    datasets: tuple[tuple[int, int, int], ...]
    samples: tuple[tuple[int, int, int, int], ...]
    source_parts: tuple[tuple[str, str], ...]

    def owner_digest(self, site: int) -> str:
        """Bind empty parents and every native child, rather than just row totals."""
        if type(site) is not int or site not in self.sites:
            raise ValueError("Reference site is not a declared native owner")
        payload = {
            "site": site,
            "units": [row for row in self.units if row[0] == site],
            "datasets": [row for row in self.datasets if row[0] == site],
            "samples": [row for row in self.samples if row[0] == site],
        }
        return sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()


def _native_id(value: object) -> int:
    if type(value) is not int or value < 1:
        raise ValueError("Native owner IDs require positive JSON integers")
    return value


def _scope_ids(
    content: bytes, *, trusted_sha256: str, register_sha256: str
) -> set[int]:
    """Scope membership is a custody assertion, not an analysis or disclosure grant."""
    if sha256(content).hexdigest() != trusted_sha256:
        raise ValueError("Independent source-scope capture differs from its pin")
    body = decode_neotoma_source(content)
    results = body.get("results")
    if (
        not isinstance(results, list)
        or not results
        or any(not isinstance(row, dict) for row in results)
    ):
        raise ValueError("A complete independent native source scope is required")
    identities = [_native_id(row.get("dataset_id")) for row in results]
    if len(set(identities)) != len(identities):
        raise ValueError("Independent native source scope repeats a dataset")
    if any(
        type(body.get(key)) is not int or body[key] != len(identities)
        for key in ("result_count", "selected_dataset_count", "retained_dataset_count")
    ):
        raise ValueError("Independent source-scope denominators disagree")
    if body.get("register_sha256") != register_sha256:
        raise ValueError("Independent source scope names another register edition")
    return set(identities)


def _owners_from_parts(
    parts: Sequence[tuple[str, bytes]],
    dataset_scope: set[int],
    *,
    source_snapshot: str,
    scope_sha256: str,
    register_sha256: str,
) -> NativeReference:
    """Inspect only native owner fields; do not extract values, ages or geography."""
    sites: set[int] = set()
    units: dict[int, tuple[int, int]] = {}
    datasets: dict[int, tuple[int, int, int]] = {}
    samples: dict[int, tuple[int, int, int, int]] = {}
    for _name, content in parts:
        body = decode_neotoma_source(content)
        rows = body.get("rows")
        if not isinstance(rows, list):
            raise ValueError("Native source part has no row roster")
        for entry in rows:
            if not isinstance(entry, dict) or not isinstance(entry.get("site"), dict):
                raise ValueError("Native source row has no site owner")
            site: dict[str, Any] = entry["site"]
            unit = site.get("collectionunit")
            if not isinstance(unit, dict):
                raise ValueError("Native source row has no collection owner")
            # Spell out the documented native path independently of the planner
            # and count producer. A malformed present inner path never falls back.
            dataset = unit["dataset"] if "dataset" in unit else site.get("dataset")
            if not isinstance(dataset, dict):
                raise ValueError("Native source row has no dataset owner")
            dataset_id = _native_id(dataset.get("datasetid"))
            if dataset_id not in dataset_scope:
                continue
            site_id = _native_id(site.get("siteid"))
            unit_id = _native_id(unit.get("collectionunitid"))
            if unit_id in units and units[unit_id] != (site_id, unit_id):
                raise ValueError("Native unit has conflicting site owners")
            if dataset_id in datasets:
                raise ValueError("Repeated native dataset is not an independent source")
            sites.add(site_id)
            units[unit_id] = (site_id, unit_id)
            datasets[dataset_id] = (site_id, unit_id, dataset_id)
            source_samples = dataset.get("samples")
            if not isinstance(source_samples, list):
                raise ValueError("Native dataset has no sample roster")
            for sample in source_samples:
                if not isinstance(sample, dict):
                    raise ValueError("Native sample owner is malformed")
                sample_id = _native_id(sample.get("sampleid"))
                if sample_id in samples:
                    raise ValueError("Repeated or reassigned native sample owner")
                samples[sample_id] = (site_id, unit_id, dataset_id, sample_id)
    if set(datasets) != dataset_scope:
        raise ValueError(
            "Independent reference does not cover the declared dataset scope"
        )
    return NativeReference(
        source_snapshot,
        scope_sha256,
        register_sha256,
        tuple(sorted(sites)),
        tuple(sorted(units.values())),
        tuple(sorted(datasets.values())),
        tuple(sorted(samples.values())),
        tuple((name, sha256(content).hexdigest()) for name, content in parts),
    )


def read_native_reference(
    raw_root: Path,
    normalized_root: Path,
    *,
    scope_capture: bytes,
    trusted_scope_sha256: str,
    register_sha256: str,
) -> NativeReference:
    """Use the canonical source validator and a separately pinned scope roster.

    This technical reference audits membership in the declared source frame.
    Count, chronology, metadata and disclosure permissions must still be checked
    by the actual analytical materializers before any value computation.
    """
    dataset_scope = _scope_ids(
        scope_capture,
        trusted_sha256=trusted_scope_sha256,
        register_sha256=register_sha256,
    )
    evidence = read_neotoma_evidence(raw_root, normalized_root)
    captured: list[tuple[str, bytes]] = []
    for name, expected in evidence.raw_files:
        if not name.startswith("part-") or not name.endswith(".json"):
            continue
        content = read_regular_file(
            evidence.raw_root / name, max_bytes=128 * 1024 * 1024
        )
        if sha256(content).hexdigest() != expected:
            raise ValueError("Native source changed before independent owner capture")
        captured.append((name, content))
    snapshot = evidence.manifest().get("source_snapshot_id")
    if not isinstance(snapshot, str) or not snapshot:
        raise ValueError("A native source snapshot identity is required")
    reference = _owners_from_parts(
        captured,
        dataset_scope,
        source_snapshot=snapshot,
        scope_sha256=trusted_scope_sha256,
        register_sha256=register_sha256,
    )
    evidence.assert_unchanged()
    return reference
