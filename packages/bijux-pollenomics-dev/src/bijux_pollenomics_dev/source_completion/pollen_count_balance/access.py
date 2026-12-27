"""Capture the reviewed per-source count-use boundary before numeric accounting."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)
from bijux_pollenomics.evidence.source_use.materialization import InternalResult

from ..swedish_source_use.neotoma_public import materialize_public_observations


@dataclass(frozen=True)
class CountAccess:
    """Per-source guarded results and the exact captured authority inputs."""

    permitted: Mapping[int, InternalResult]
    refusals: Mapping[int, str]
    files: tuple[tuple[Path, bytes], ...]
    capture_sha256: str
    metadata: Mapping[int, InternalResult] = field(default_factory=dict)
    qualifications: Mapping[int, dict[str, Any]] = field(default_factory=dict)
    purpose: str = "swedish-count-balance"
    _reviewer_records: tuple[DecisionRecord, ...] = field(default=(), repr=False)
    _reviewer_context: tuple[tuple[str, str], ...] = field(default=(), repr=False)
    _verify_reviewer: DecisionVerifier | None = field(default=None, repr=False)

    def assert_unchanged(self) -> None:
        """Do not label a calculation with authority files replaced during it."""
        for path, captured in self.files:
            if read_regular_file(path, max_bytes=128 * 1024 * 1024) != captured:
                raise ValueError("Count-use authority changed during accounting")

    def receipt(self) -> dict[str, Any]:
        """Preserve every scoped authority and condition, including attribution."""
        return {
            "purpose": self.purpose,
            "capture_receipt_sha256": self.capture_sha256,
            "authority_input_sha256": {
                str(path): sha256(raw).hexdigest() for path, raw in self.files
            },
            "permitted": {
                f"neotoma:dataset:{identity}": {
                    "plan": asdict(result.plan),
                    "authorities": [asdict(item) for item in result.authorities],
                }
                for identity, result in sorted(self.permitted.items())
            },
            "blocked": {
                f"neotoma:dataset:{identity}": reason
                for identity, reason in sorted(self.refusals.items())
            },
            "metadata_authorities": {
                f"neotoma:dataset:{identity}": [
                    asdict(item) for item in result.authorities
                ]
                for identity, result in sorted(self.metadata.items())
            },
            "source_qualifications": {
                f"neotoma:dataset:{identity}": qualification
                for identity, qualification in sorted(self.qualifications.items())
            },
            "scope": "per-source counts and separately guarded attribution/method/sample-support metadata for analysis/internal/derivative and private internal export; only explicitly recorded coordinate uses; no ages, public release or scientific admission",
        }


def capture_access(
    evidence: NeotomaEvidence,
    dataset_ids: tuple[int, ...],
    *,
    policy: Path,
    capture_receipt: Path,
    trusted_capture_sha256: str,
    public_responses: Path,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
    purpose: str = "swedish-count-balance",
) -> CountAccess:
    """Use independently pinned public correspondence; never mint an allowance."""
    captured_records = tuple(reviewer_records)
    captured_context = tuple(sorted((reviewer_context or {}).items()))
    responses = {
        identity: public_responses / f"{identity}.json"
        for identity in dataset_ids
        if (public_responses / f"{identity}.json").exists()
        or (public_responses / f"{identity}.json").is_symlink()
    }
    paths = (policy, capture_receipt, *responses.values())
    files = tuple(
        (path, read_regular_file(path, max_bytes=128 * 1024 * 1024)) for path in paths
    )
    permitted, refusals = materialize_public_observations(
        evidence,
        dataset_ids,
        policy_bytes=files[0][1],
        capture_receipt_bytes=files[1][1],
        trusted_capture_sha256=trusted_capture_sha256,
        public_responses={
            identity: dict(files)[path] for identity, path in responses.items()
        },
        reviewer_records=captured_records,
        reviewer_context=dict(captured_context),
        verify_reviewer=verify_reviewer,
        purpose=purpose,
    )
    if set(permitted) & set(refusals) or set(permitted) | set(refusals) != set(
        dataset_ids
    ):
        raise ValueError("Count-use outcomes do not partition the registered sources")
    access = CountAccess(
        permitted,
        refusals,
        files,
        trusted_capture_sha256,
        purpose=purpose,
        _reviewer_records=captured_records,
        _reviewer_context=captured_context,
        _verify_reviewer=verify_reviewer,
    )
    access.assert_unchanged()
    return access
