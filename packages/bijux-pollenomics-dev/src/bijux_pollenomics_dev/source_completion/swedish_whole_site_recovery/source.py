"""Fresh independent source-use transactions for a whole-site review."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
import pickle
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    NeotomaEvidence,
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)

from ..pollen_count_balance.source import collect
from ..swedish_source_use.neotoma_chronology import materialize_selected_chronology
from ..swedish_source_use.purposes import OBSERVED_PROFILES
from .chronology_source import CHRONOLOGY_PURPOSE, bind_chronology, target_roster
from .roster import WholeSiteRoster, whole_site_roster


def _projection_digest(
    counts: dict[str, Any], chronologies: dict[str, dict[str, Any]]
) -> str:
    # The digest is an in-process mutation guard, not authentication of code or inputs.
    return sha256(pickle.dumps((counts, chronologies), protocol=5)).hexdigest()


@dataclass(frozen=True)
class SourceReview:
    """Separately assessed private source inputs; no selected chronology."""

    counts: dict[str, Any]
    roster: WholeSiteRoster
    chronologies: dict[str, dict[str, Any]]
    source_evidence: NeotomaEvidence
    authority_files: tuple[tuple[Path, bytes], ...]
    absent_authority_files: tuple[Path, ...]
    projection_sha256: str
    register: Path
    register_sha256: str
    screen: Path
    screen_sha256: str

    def assert_unchanged(self) -> None:
        """Refuse changed source, register, screen or authority before publication."""
        self.source_evidence.assert_unchanged()
        if _projection_digest(self.counts, self.chronologies) != self.projection_sha256:
            raise ValueError("Source review projection changed during publication")
        for path, raw in self.authority_files:
            if read_regular_file(path, max_bytes=128 * 1024 * 1024) != raw:
                raise ValueError("Source-use authority changed during review")
        if any(
            path.exists() or path.is_symlink() for path in self.absent_authority_files
        ):
            raise ValueError("An absent source-use authority appeared during review")
        for path, expected in (
            (self.register, self.register_sha256),
            (self.screen, self.screen_sha256),
        ):
            if (
                sha256(read_regular_file(path, max_bytes=128 * 1024 * 1024)).hexdigest()
                != expected
            ):
                raise ValueError("Register or screen changed during review")


def capture_source_review(
    raw_root: Path,
    normalized_root: Path,
    register: Path,
    register_sha256: str,
    screen: Path,
    *,
    authority: Path,
    capture_sha256: str,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> SourceReview:
    """Evaluate intended private observed-profile and chronology uses separately."""
    policy = authority / "neotoma-policy.html"
    capture = authority / "current-public-dataset-comparison.json"
    public_responses = authority / "public-downloads"
    records = tuple(reviewer_records)
    context = dict(reviewer_context or {})
    counts = collect(
        raw_root,
        normalized_root,
        register,
        register_sha256,
        screen,
        policy=policy,
        capture_receipt=capture,
        trusted_capture_sha256=capture_sha256,
        public_responses=public_responses,
        historical_records=authority,
        reviewer_records=records,
        reviewer_context=context,
        verify_reviewer=verify_reviewer,
        purpose=OBSERVED_PROFILES,
    )
    roster = whole_site_roster(counts["samples"])
    targets = target_roster(roster)
    evidence = read_neotoma_evidence(raw_root, normalized_root)
    if (
        counts["source_inputs"] != evidence.input_records()
        or counts["source_snapshot_id"] != evidence.manifest()["source_snapshot_id"]
    ):
        raise ValueError("Count and chronology source snapshots differ")
    # Pin all transaction inputs, including any historically qualified fallbacks.
    expected = counts["source_use"]["authority_input_sha256"]
    paths = {Path(path) for path in expected}
    paths.update({policy, capture})
    optional_paths: set[Path] = set()
    for identity in targets:
        for path in (
            public_responses / f"{identity}.json",
            authority / f"datacite-{identity}-0.json",
            authority / f"datacite-{identity}-1.json",
        ):
            optional_paths.add(path)
            if path.exists() or path.is_symlink():
                paths.add(path)
    absent_authority_files = tuple(sorted(optional_paths - paths))
    authority_files = tuple(
        (path, read_regular_file(path, max_bytes=128 * 1024 * 1024))
        for path in sorted(paths)
    )
    by_path = dict(authority_files)
    if any(
        sha256(by_path[Path(path)]).hexdigest() != digest
        for path, digest in expected.items()
    ):
        raise ValueError("Count-use authority changed before chronology review")
    granted, refused = materialize_selected_chronology(
        evidence,
        targets,
        policy_bytes=by_path[policy],
        capture_receipt_bytes=by_path[capture],
        trusted_capture_sha256=capture_sha256,
        public_responses={
            key: by_path[path]
            for key in targets
            if (path := public_responses / f"{key}.json") in by_path
        },
        historical_records=authority,
        purpose=CHRONOLOGY_PURPOSE,
        reviewer_records=records,
        reviewer_context=context,
        verify_reviewer=verify_reviewer,
    )
    for identity, result in granted.items():
        key = f"neotoma:dataset:{identity}"
        count_plan = counts["source_use"]["permitted"].get(key)
        if count_plan is not None and tuple(
            asdict(item) for item in result.plan.sources
        ) != tuple(count_plan["plan"]["sources"]):
            raise ValueError(
                "Count and chronology authority identify different sources"
            )
    chronologies = bind_chronology(evidence, roster, granted, refused)
    output = SourceReview(
        counts,
        roster,
        chronologies,
        evidence,
        authority_files,
        absent_authority_files,
        _projection_digest(counts, chronologies),
        register,
        register_sha256,
        screen,
        counts["retained_screen_sha256"],
    )
    output.assert_unchanged()
    return output
