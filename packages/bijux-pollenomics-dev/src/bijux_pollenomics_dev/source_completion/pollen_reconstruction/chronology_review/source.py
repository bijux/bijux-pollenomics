"""Reassess the exact registered chronology cohorts under current source authority."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    NeotomaEvidence,
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from ...pollen_count_balance.source import require_register_sources
from ...swedish_register.coverage import coverage
from ...swedish_source_use.neotoma_chronology import materialize_selected_chronology
from ...swedish_source_use.neotoma_json import decode_neotoma_source
from ...swedish_whole_site_recovery.chronology_source import (
    CHRONOLOGY_PURPOSE,
    bind_chronology_samples,
    chronology_targets,
)

# These are distinct declared cohorts. The historical comparison additionally
# applies its retained candidate screen, independent of the decision roster.
DECISION_DATASETS = frozenset(
    {4200, 4496, 19909, 21790, 53969, 53970, 53982, 54004, 54005}
)
COMPARISON_DATASETS = frozenset({4042, 4141, 4496, 19909, 21790, 45311, 45314})
REVIEW_DATASETS = DECISION_DATASETS | COMPARISON_DATASETS
_OWNER_FIELDS = (
    "sample_id",
    "site_id",
    "collection_unit_id",
    "dataset_id",
    "country_code",
)


@dataclass(frozen=True, slots=True)
class ReviewInputs:
    """Independent private input locations and expected register/capture identities."""

    raw_root: Path
    normalized_root: Path
    register: Path
    register_sha256: str
    screen: Path
    authority: Path
    capture_sha256: str


@dataclass(frozen=True, slots=True)
class SourceReview:
    """Freshly bound source values and the evidence to recheck before release."""

    samples: tuple[dict[str, Any], ...]
    chronologies: dict[str, dict[str, Any]]
    provenance: dict[str, Any]
    evidence: NeotomaEvidence
    input_digests: tuple[tuple[Path, str], ...]
    absent_inputs: tuple[Path, ...]

    def assert_unchanged(self) -> None:
        """Refuse source or authority changes between assessment and publication."""
        self.evidence.assert_unchanged()
        for path, digest in self.input_digests:
            if (
                sha256(read_regular_file(path, max_bytes=128 * 1024 * 1024)).hexdigest()
                != digest
            ):
                raise ValueError(
                    f"Chronology review input changed during use: {path.name}"
                )
        if any(path.exists() or path.is_symlink() for path in self.absent_inputs):
            raise ValueError("An absent chronology authority input appeared during use")


def _dataset_number(row: dict[str, Any]) -> int:
    return int(row["dataset_id"].removeprefix("neotoma:dataset:"))


def _owner_index(rows: list[dict[str, Any]]) -> dict[str, tuple[str, ...]]:
    index = {row["sample_id"]: tuple(row[key] for key in _OWNER_FIELDS) for row in rows}
    if len(index) != len(rows):
        raise ValueError("Chronology review repeats a native sample owner")
    return index


def _registered_samples(
    register: bytes, screen: bytes, evidence: NeotomaEvidence
) -> tuple[dict[str, Any], ...]:
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    table = pq.read_table(pa.BufferReader(register))
    screen_document = decode_neotoma_source(screen)
    require_register_sources(
        coverage(table)["provenance"],
        evidence.manifest(),
        evidence.manifest_bytes,
        screen_document,
        screen,
    )
    registered = [
        row
        for row in table.to_pylist()
        if row["entity_kind"] == "sample" and _dataset_number(row) in REVIEW_DATASETS
    ]
    native_rows = (source.payload() for source in evidence.rows("samples"))
    native = [row for row in native_rows if _dataset_number(row) in REVIEW_DATASETS]
    if (
        {_dataset_number(row) for row in registered} != set(REVIEW_DATASETS)
        or _owner_index(registered) != _owner_index(native)
        or any(row["country_code"] != "SE" for row in registered)
    ):
        raise ValueError(
            "Registered chronology samples differ from their scoped native owners"
        )
    screen_rows = [
        row
        for row in screen_document["sample_decisions"]
        if _dataset_number(row) in REVIEW_DATASETS
    ]
    if _owner_index(screen_rows) != _owner_index(registered):
        raise ValueError("Chronology screen does not cover the same native owners")
    status = {row["sample_id"]: row["screen_status"] for row in screen_rows}
    if any(row["screen_status"] != status[row["sample_id"]] for row in registered):
        raise ValueError("Chronology register and screen candidate dispositions differ")
    return tuple(
        {key: row[key] for key in (*_OWNER_FIELDS, "screen_status")}
        for row in sorted(registered, key=lambda row: row["sample_id"])
    )


def capture_review(inputs: ReviewInputs) -> SourceReview:
    """Authorize selected source fields afresh without assessing pollen counts."""
    register = read_regular_file(inputs.register, max_bytes=64 * 1024 * 1024)
    if sha256(register).hexdigest() != inputs.register_sha256:
        raise ValueError("Chronology review register differs from its trusted pin")
    screen = read_regular_file(inputs.screen, max_bytes=128 * 1024 * 1024)
    evidence = read_neotoma_evidence(inputs.raw_root, inputs.normalized_root)
    samples = _registered_samples(register, screen, evidence)
    targets = chronology_targets(samples)
    policy = inputs.authority / "neotoma-policy.html"
    capture = inputs.authority / "current-public-dataset-comparison.json"
    public = {
        identity: inputs.authority / "public-downloads" / f"{identity}.json"
        for identity in targets
    }
    optional = set(public.values()) | {
        inputs.authority / f"datacite-{identity}-{ordinal}.json"
        for identity in targets
        for ordinal in (0, 1)
    }
    present = {path for path in optional if path.exists() or path.is_symlink()}
    authority_bytes = {
        path: read_regular_file(path, max_bytes=128 * 1024 * 1024)
        for path in sorted(present | {policy, capture})
    }
    granted, refused = materialize_selected_chronology(
        evidence,
        targets,
        policy_bytes=authority_bytes[policy],
        capture_receipt_bytes=authority_bytes[capture],
        trusted_capture_sha256=inputs.capture_sha256,
        public_responses={
            identity: authority_bytes[path]
            for identity, path in public.items()
            if path in authority_bytes
        },
        historical_records=inputs.authority,
        purpose=CHRONOLOGY_PURPOSE,
    )
    chronologies = bind_chronology_samples(evidence, samples, granted, refused)
    guard = {path: sha256(value).hexdigest() for path, value in authority_bytes.items()}
    source = SourceReview(
        samples,
        chronologies,
        {
            "source_snapshot_id": evidence.manifest()["source_snapshot_id"],
            "register_sha256": inputs.register_sha256,
            "screen_sha256": sha256(screen).hexdigest(),
            "capture_sha256": inputs.capture_sha256,
            "authority_member_sha256": {
                path.relative_to(inputs.authority).as_posix(): guard[path]
                for path in sorted(authority_bytes)
            },
            "purpose": CHRONOLOGY_PURPOSE,
        },
        evidence,
        tuple(
            sorted(
                {
                    **guard,
                    inputs.register: inputs.register_sha256,
                    inputs.screen: sha256(screen).hexdigest(),
                }.items()
            )
        ),
        tuple(sorted(optional - present)),
    )
    source.assert_unchanged()
    return source
