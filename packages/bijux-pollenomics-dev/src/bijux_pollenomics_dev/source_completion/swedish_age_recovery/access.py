"""Authorize the source classes used by a retained chronology-recovery audit."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id
from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.collection.sources.neotoma.source_ownership.native_dataset import (
    native_dataset,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal

from ..pollen_count_balance.access import CountAccess, capture_access
from ..pollen_count_balance.licensed_native import materialize_count_details
from ..swedish_recent_ages.capture import capture_signed_frame


@dataclass(frozen=True)
class RecoveryAccess:
    """Evaluated source-class transactions, distinct from scientific admission."""

    counts: CountAccess
    chronology_review: dict[str, Any]

    def receipt(self) -> dict[str, Any]:
        """Retain the separate authorities and conditions for later inspection."""
        return {
            "count_balance": self.counts.receipt(),
            "chronology_review": self.chronology_review["source_use_authorities"],
            "scope": "private count-balance and chronology review; no scientific admission or public release",
        }


def licensed_site_names(
    evidence: NeotomaEvidence, access: RecoveryAccess
) -> dict[str, str | None]:
    """Project names from the exact licensed metadata bytes, retaining conflicts."""
    captured = {sha256(raw).hexdigest(): raw for _, raw in access.counts.files}
    raw_paths = {digest: name for name, digest in evidence.raw_files}
    names: dict[str, set[str | None]] = defaultdict(set)
    for identity, result in access.counts.metadata.items():
        if len(result.plan.sources) != 1 or result.plan.data_classes != ("metadata",):
            raise ValueError("Recovery metadata authority has another source scope")
        source = result.plan.sources[0]
        if source.native_key != f"neotoma:dataset:{identity}":
            raise ValueError("Recovery metadata source owner differs")
        digest = source.evidence_sha256
        raw = captured.get(digest)
        if raw is None and digest in raw_paths:
            raw = read_regular_file(
                evidence.raw_root / raw_paths[digest], max_bytes=128 * 1024 * 1024
            )
        if raw is None or sha256(raw).hexdigest() != digest:
            raise ValueError("Recovery metadata source bytes are unavailable")
        body = json.loads(raw)
        rows = body.get("rows") if "rows" in body else body.get("data")
        if not isinstance(rows, list):
            raise ValueError("Recovery metadata source has no row array")
        matching: list[dict[str, Any]] = []
        for row in rows:
            site = row.get("site") if isinstance(row, dict) else None
            dataset = native_dataset(site) if isinstance(site, dict) else None
            if (
                isinstance(site, dict)
                and isinstance(dataset, dict)
                and dataset.get("datasetid") == identity
            ):
                matching.append(site)
        if len(matching) != 1:
            raise ValueError("Recovery metadata source owner is ambiguous")
        site = matching[0]
        name, number = site.get("sitename"), site.get("siteid")
        if (
            type(number) is not int
            or number <= 0
            or (name is not None and not isinstance(name, str))
        ):
            raise ValueError("Recovery metadata site name or owner is invalid")
        names[f"neotoma:site:{number}"].add(name)
    evidence.assert_unchanged()
    access.counts.assert_unchanged()
    return {
        key: next(iter(values)) if len(values) == 1 else None
        for key, values in names.items()
    }


def sample_roster(
    evidence: NeotomaEvidence, dataset_ids: frozenset[str] | None = None
) -> dict[int, tuple[int, ...]]:
    """Select only native owner identities before analytical source use."""
    result: dict[int, list[int]] = defaultdict(list)
    seen: set[int] = set()
    for row in evidence.rows("samples"):
        sample = row.payload()
        if dataset_ids is not None and sample.get("dataset_id") not in dataset_ids:
            continue
        values = []
        for field, prefix in (
            ("dataset_id", "neotoma:dataset:"),
            ("sample_id", "neotoma:sample:"),
        ):
            value = sample.get(field)
            if not isinstance(value, str) or not value.startswith(prefix):
                raise ValueError("Recovery source owner is unavailable")
            number = positive_native_id(value[len(prefix) :], allow_decimal_text=True)
            if value != f"{prefix}{number}":
                raise ValueError("Recovery source owner is not canonical")
            values.append(number)
        dataset, identity = values
        if identity in seen:
            raise ValueError("Recovery source sample identity is repeated")
        seen.add(identity)
        result[dataset].append(identity)
    if not result:
        raise ValueError("Recovery source sample roster is empty")
    if (
        dataset_ids is not None
        and {f"neotoma:dataset:{number}" for number in result} != dataset_ids
    ):
        raise ValueError(
            "Recovery source dataset roster differs from the pinned screen"
        )
    return {key: tuple(sorted(values)) for key, values in sorted(result.items())}


def authorize_recovery(
    evidence: NeotomaEvidence,
    authority: Path,
    capture_sha256: str,
    *,
    dataset_ids: frozenset[str],
    relational_root: Path,
    screen_path: Path,
    screen_sha256: str,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> RecoveryAccess:
    """Require both source classes before replaying a complete retained screen.

    Only assigned-SE records are re-evaluated here. Other country partitions
    remain historical screen metadata, rather than being silently reanalysed
    under a Swedish licence assessment. A missing authority refuses the audit.
    """
    targets = sample_roster(evidence, dataset_ids)
    policy = authority / "neotoma-policy.html"
    capture = authority / "current-public-dataset-comparison.json"
    counts = capture_access(
        evidence,
        tuple(targets),
        policy=policy,
        capture_receipt=capture,
        trusted_capture_sha256=capture_sha256,
        public_responses=authority / "public-downloads",
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    counts = materialize_count_details(
        evidence,
        counts,
        historical_records=authority,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    if (
        counts.refusals
        or set(counts.permitted) != set(targets)
        or set(counts.metadata) != set(targets)
    ):
        raise SourceUseRefusal("Complete recovery count and metadata use was refused")
    files = dict(counts.files)
    ages = capture_signed_frame(
        evidence.raw_root,
        relational_root,
        screen_path,
        screen_sha256,
        policy_bytes=files[policy],
        capture_receipt_bytes=files[capture],
        trusted_capture_sha256=capture_sha256,
        public_responses={
            identity: files[path]
            for identity in targets
            if (path := authority / "public-downloads" / f"{identity}.json") in files
        },
        historical_records=authority,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    if set(ages["source_use_authorities"]) != {str(key) for key in targets}:
        raise SourceUseRefusal("Recovery chronology and count source rosters differ")
    evidence.assert_unchanged()
    counts.assert_unchanged()
    return RecoveryAccess(counts, ages)
