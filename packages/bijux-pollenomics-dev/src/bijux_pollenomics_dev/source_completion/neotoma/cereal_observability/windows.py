"""Assess a separate ABBO source-window use without selecting a chronology."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    NeotomaEvidence,
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
    SourceIdentity,
)

from ...pollen_reconstruction.observed_profiles.endpoints import review_endpoints
from ...swedish_recent_ages.authorized_claims import reconcile_authorized_claims
from ...swedish_recent_ages.authorized_support import reconcile_authorized_support
from ...swedish_source_use.neotoma_chronology import materialize_public_chronology
from ...swedish_source_use.purposes import (
    CEREAL_OBSERVABILITY,
    CEREAL_REPORTING_WINDOWS,
)

DATASET = "neotoma:dataset:19913"


@dataclass(frozen=True)
class WindowAccess:
    """Private model-specific source claims and their independent use receipt."""

    review: dict[str, Any]
    evidence: NeotomaEvidence
    files: tuple[tuple[Path, bytes], ...]

    def assert_unchanged(self) -> None:
        """Keep source and licence evidence stable until private publication."""
        self.evidence.assert_unchanged()
        for path, captured in self.files:
            if read_regular_file(path, max_bytes=128 * 1024 * 1024) != captured:
                raise ValueError("Source-window authority changed during review")


def capture_reporting_windows(
    counts: dict[str, Any],
    raw_root: Path,
    normalized_root: Path,
    *,
    policy: Path,
    capture_receipt: Path,
    trusted_capture_sha256: str,
    public_responses: Path,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> WindowAccess:
    """Freshly authorize only dataset 19913 and keep every registered sample.

    Counts and selected count metadata remain under their separate purpose.
    The caller must obtain counts from the current collector; its dictionary
    is not itself a permission token. These point windows are conditional
    source classifications, not bounded membership or a selected age model.
    """
    if counts["source_use"]["purpose"] != CEREAL_OBSERVABILITY:
        raise ValueError("Source-window review requires the named count transaction")
    owners = [row for row in counts["samples"] if row["dataset_id"] == DATASET]
    if len(owners) != 107 or len({row["sample_id"] for row in owners}) != 107:
        raise ValueError("Source-window use requires all 107 registered ABBO samples")
    if any(
        row["site_id"] != "neotoma:site:13338"
        or row["collection_unit_id"] != "neotoma:collection-unit:14910"
        for row in owners
    ):
        raise ValueError("Source-window native owner differs")
    evidence = read_neotoma_evidence(raw_root, normalized_root)
    if (
        counts["source_inputs"] != evidence.input_records()
        or counts["source_snapshot_id"] != evidence.manifest()["source_snapshot_id"]
    ):
        raise ValueError("Count and source-window source identities differ")
    paths = (policy, capture_receipt, public_responses / "19913.json")
    files = tuple(
        (path, read_regular_file(path, max_bytes=128 * 1024 * 1024)) for path in paths
    )
    if any(
        sha256(raw).hexdigest()
        != counts["source_use"]["authority_input_sha256"].get(str(path))
        for path, raw in files
    ):
        raise ValueError(
            "Count authority changed before the independent window assessment"
        )
    selected = tuple(sorted(int(row["sample_id"].rsplit(":", 1)[1]) for row in owners))
    results, refused = materialize_public_chronology(
        evidence,
        {19913: selected},
        policy_bytes=files[0][1],
        capture_receipt_bytes=files[1][1],
        trusted_capture_sha256=trusted_capture_sha256,
        public_responses={19913: files[2][1]},
        purpose=CEREAL_REPORTING_WINDOWS,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    refusals = {
        row["dataset_id"]: "source_window_use_not_assessed_for_dataset"
        for row in counts["samples"]
        if row["dataset_id"] != DATASET
    }
    refusals.update(
        {f"neotoma:dataset:{key}": reason for key, reason in refused.items()}
    )
    ages: dict[str, list[dict[str, Any]]] = {}
    authorities = {}
    native_models = None
    if 19913 in results:
        result = results[19913]
        expected_source = SourceIdentity(
            DATASET,
            counts["source_snapshot_id"].removeprefix("sha256:"),
            sha256(files[2][1]).hexdigest(),
        )
        if (
            result.plan.purpose != CEREAL_REPORTING_WINDOWS
            or result.plan.sources != (expected_source,)
            or result.plan.data_classes != ("chronology", "metadata")
        ):
            raise ValueError(
                "Independent source-window authority has a different scope"
            )
        count_plan = counts["source_use"]["permitted"].get(DATASET, {}).get("plan")
        if count_plan is not None and tuple(
            asdict(source) for source in result.plan.sources
        ) != tuple(count_plan["sources"]):
            raise ValueError(
                "Count and window sources differ despite their distinct purposes"
            )
        fields = result.value
        if (fields["dataset_id"], fields["site_id"], fields["collection_unit_id"]) != (
            19913,
            13338,
            14910,
        ):
            raise ValueError("Authorized source-window owner differs")
        claims = [
            {**row.payload(), "_source_locator": row.locator()}
            for row in evidence.rows("age_claims")
            if row.payload().get("dataset_id") == DATASET
            and row.payload().get("subject_type") == "sample"
        ]
        bound = reconcile_authorized_claims(fields, claims)
        native_samples = [
            row.payload()
            for row in evidence.rows("samples")
            if row.payload().get("dataset_id") == DATASET
        ]
        reconcile_authorized_support(fields, native_samples, None)
        models = {
            row.payload()["chronology_id"]: row.payload()
            for row in evidence.rows("chronologies")
            if row.payload().get("collection_unit_id")
            == "neotoma:collection-unit:14910"
        }
        for model in {
            claim["chronology_id"]
            for record in bound.values()
            for claim in record["claims"]
            if claim.get("chronology_id") is not None
        }:
            if model not in models:
                raise ValueError("Authorized native source model is unavailable")
            reconcile_authorized_support(fields, native_samples, models[model])
        ages = {sid: record["claims"] for sid, record in bound.items()}
        native_models = fields["chronologies"]
        authorities[DATASET] = {
            "sources": [asdict(source) for source in result.plan.sources],
            "purpose": result.plan.purpose,
            "records": [asdict(record) for record in result.authorities],
        }
    # Reuse canonical source claim ownership and point-window rules, without
    # consuming its historical-lookup detection/pair labels (no lookup is supplied).
    reviewed = review_endpoints({**counts, "samples": owners}, [], ages, refusals)
    access = WindowAccess(
        {
            "purpose": CEREAL_REPORTING_WINDOWS,
            "source_age_rows": reviewed["source_age_rows"],
            "model_profile_refusals": reviewed["model_profile_refusals"],
            "profile_windows": [
                {
                    key: row[key]
                    for key in (
                        "dataset_id",
                        "chronology_id",
                        "window",
                        "lower_inclusive_bp",
                        "upper_exclusive_bp",
                        "sample_ids",
                        "sample_count",
                    )
                }
                for row in reviewed["profile_windows"]
            ],
            "authorized_source_ages": ages,
            "native_models": native_models,
            "authorities": authorities,
            "refusals": refusals,
            "authority_input_sha256": {
                str(path): sha256(raw).hexdigest() for path, raw in files
            },
            "scope": "dataset 19913 only; every native model/claim retained; conditional source points, not bounded-age membership, selected chronology or public export",
        },
        evidence,
        files,
    )
    access.assert_unchanged()
    return access
