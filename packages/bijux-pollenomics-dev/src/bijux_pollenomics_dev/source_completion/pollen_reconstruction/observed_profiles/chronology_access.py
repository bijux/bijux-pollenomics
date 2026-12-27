"""Join private observed counts and selected native ages under one source purpose."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from typing import Any, TypedDict

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)

from ...pollen_count_balance.source import collect
from ...swedish_recent_ages.authorized_claims import reconcile_authorized_claims
from ...swedish_recent_ages.authorized_support import reconcile_authorized_support
from ...swedish_source_use.neotoma_chronology import (
    materialize_public_chronology,
    materialize_selected_chronology,
)
from ...swedish_source_use.purposes import (
    LABORATORY_EVIDENCE,
    OBSERVED_PROFILES,
    TEMPORAL_POOLING,
)


class _SourceArguments(TypedDict):
    policy_bytes: bytes
    capture_receipt_bytes: bytes
    trusted_capture_sha256: str
    public_responses: Mapping[int, bytes]
    purpose: str
    reviewer_records: Sequence[DecisionRecord]
    reviewer_context: Mapping[str, str] | None
    verify_reviewer: DecisionVerifier | None


def collect_profile_inputs(
    raw_root: Path,
    normalized_root: Path,
    register: Path,
    register_sha256: str,
    retained_screen: Path,
    *,
    policy: Path,
    capture_receipt: Path,
    trusted_capture_sha256: str,
    public_responses: Path,
    historical_records: Path | None = None,
    purpose: str = OBSERVED_PROFILES,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
    include_model_rosters: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Obtain both source-class assessments in one immutable decision context.

    No caller-supplied count result or serialized permission receipt is accepted.
    A new count denial is applied before counts or ages enter this computation.
    Each supported purpose receives a separate count and chronology assessment;
    neither authorizes public release or selects a scientific chronology.
    """
    if purpose not in {OBSERVED_PROFILES, LABORATORY_EVIDENCE, TEMPORAL_POOLING}:
        raise ValueError("Unsupported joined chronology purpose")
    records = tuple(reviewer_records)
    context = dict(reviewer_context or {})
    counts = collect(
        raw_root,
        normalized_root,
        register,
        register_sha256,
        retained_screen,
        policy=policy,
        capture_receipt=capture_receipt,
        trusted_capture_sha256=trusted_capture_sha256,
        public_responses=public_responses,
        historical_records=historical_records,
        reviewer_records=records,
        reviewer_context=context,
        verify_reviewer=verify_reviewer,
        purpose=purpose,
    )
    ages = _capture_source_ages(
        counts,
        raw_root,
        normalized_root,
        policy=policy,
        capture_receipt=capture_receipt,
        trusted_capture_sha256=trusted_capture_sha256,
        public_responses=public_responses,
        historical_records=historical_records,
        purpose=purpose,
        reviewer_records=records,
        reviewer_context=context,
        verify_reviewer=verify_reviewer,
        include_model_rosters=include_model_rosters,
    )
    return counts, ages


def _capture_source_ages(
    counts: dict[str, Any],
    raw_root: Path,
    normalized_root: Path,
    *,
    policy: Path,
    capture_receipt: Path,
    trusted_capture_sha256: str,
    public_responses: Path,
    historical_records: Path | None,
    purpose: str = OBSERVED_PROFILES,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
    include_model_rosters: bool = False,
) -> dict[str, Any]:
    """Verify source authority afresh; a historical CSV cannot authorize ages.

    A refused age source remains unavailable for endpoint inference while its
    separately permitted native-depth counts remain visible.
    """
    if purpose not in {OBSERVED_PROFILES, LABORATORY_EVIDENCE, TEMPORAL_POOLING}:
        raise ValueError("Unsupported joined chronology purpose")
    if counts["source_use"]["purpose"] != purpose:
        raise ValueError("Observed counts have a different source-use purpose")
    evidence = read_neotoma_evidence(raw_root, normalized_root)
    if (
        counts["source_inputs"] != evidence.input_records()
        or counts["source_snapshot_id"] != evidence.manifest()["source_snapshot_id"]
    ):
        raise ValueError("Count and chronology source evidence differ")
    captured = tuple(
        (Path(path), read_regular_file(Path(path), max_bytes=128 * 1024 * 1024))
        for path in counts["source_use"]["authority_input_sha256"]
    )
    if any(
        sha256(raw).hexdigest()
        != counts["source_use"]["authority_input_sha256"][str(path)]
        for path, raw in captured
    ):
        raise ValueError("Count-use authority changed before chronology review")
    values = dict(captured)
    public = {
        int(path.stem): raw
        for path, raw in captured
        if path.parent == public_responses and path.stem.isdecimal()
    }
    targets: dict[int, list[int]] = defaultdict(list)
    permitted = set(counts["source_use"]["permitted"])
    selected_samples = []
    for sample in counts["samples"]:
        if sample["dataset_id"] in permitted:
            targets[int(sample["dataset_id"].rsplit(":", 1)[1])].append(
                int(sample["sample_id"].rsplit(":", 1)[1])
            )
            selected_samples.append(sample)
    if not targets:
        return {
            "ages": {},
            "refusals": {
                row["dataset_id"]: "source_count_use_refused"
                for row in counts["samples"]
            },
            "authorities": {},
        }
    common: _SourceArguments = {
        "policy_bytes": values[policy],
        "capture_receipt_bytes": values[capture_receipt],
        "trusted_capture_sha256": trusted_capture_sha256,
        "public_responses": public,
        "purpose": purpose,
        "reviewer_records": reviewer_records,
        "reviewer_context": reviewer_context,
        "verify_reviewer": verify_reviewer,
    }
    source_roster = {key: tuple(sorted(samples)) for key, samples in targets.items()}
    if historical_records is None:
        granted, refused = materialize_public_chronology(
            evidence, source_roster, **common
        )
    else:
        granted, refused = materialize_selected_chronology(
            evidence, source_roster, historical_records=historical_records, **common
        )
    by_dataset: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for source in evidence.rows("age_claims"):
        row = source.payload()
        if row.get("subject_type") == "sample":
            by_dataset[row["dataset_id"]].append(
                {**row, "_source_locator": source.locator()}
            )
    native_samples = {}
    for source in evidence.rows("samples"):
        row = source.payload()
        native_samples[row["sample_id"]] = row
    models = {}
    for source in evidence.rows("chronologies"):
        row = source.payload()
        models[row["chronology_id"]] = row
    ages = {}
    authorities = {}
    model_rosters = {}
    for identity, result in granted.items():
        name = f"neotoma:dataset:{identity}"
        count_plan = counts["source_use"]["permitted"][name]["plan"]
        if result.plan.purpose != purpose or tuple(
            asdict(source) for source in result.plan.sources
        ) != tuple(count_plan["sources"]):
            raise ValueError(
                "Count and chronology authority identify different source bytes"
            )
        fields = result.value
        if include_model_rosters:
            model_rosters[name] = {
                key: fields[key]
                for key in (
                    "site_id",
                    "collection_unit_id",
                    "dataset_id",
                    "chronologies",
                )
            }
        bound = reconcile_authorized_claims(fields, by_dataset[name])
        roster = [
            native_samples[row["sample_id"]]
            for row in selected_samples
            if row["dataset_id"] == name
        ]
        for model_id in {
            claim["chronology_id"]
            for value in bound.values()
            for claim in value["claims"]
            if claim.get("chronology_id") is not None
        }:
            if model_id not in models:
                raise ValueError("Historical age model owner is unavailable")
            reconcile_authorized_support(fields, roster, models[model_id])
        ages.update({sid: value["claims"] for sid, value in bound.items()})
        authorities[name] = {
            "sources": [asdict(source) for source in result.plan.sources],
            "purpose": result.plan.purpose,
            "records": [asdict(item) for item in result.authorities],
        }
    refusals = {
        f"neotoma:dataset:{identity}": reason for identity, reason in refused.items()
    }
    refusals.update(
        {
            row["dataset_id"]: "source_count_use_refused"
            for row in counts["samples"]
            if row["dataset_id"] not in permitted
        }
    )
    evidence.assert_unchanged()
    if any(
        read_regular_file(path, max_bytes=128 * 1024 * 1024) != raw
        for path, raw in captured
    ):
        raise ValueError("Source authority changed during chronology review")
    return {
        "ages": ages,
        "refusals": refusals,
        "authorities": authorities,
        "scope": "private_historical_lookup_source_points_no_chronology_selection_or_scientific_admission",
        **({"model_rosters": model_rosters} if include_model_rosters else {}),
    }
