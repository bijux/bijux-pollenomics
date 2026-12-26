"""Replay the shared prerequisite policy only within authorized Swedish owners."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from bijux_pollenomics.analysis.lra.materialization.neotoma.accounting import (
    source_accounting,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
    sample_screen_decision,
    validate_observation_projection,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.series import (
    source_element_status,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence

from ..pollen_count_balance.native import native_tokens, observation_token


def replay_assigned_screen(evidence: NeotomaEvidence) -> dict[str, Any]:
    """Keep the screen policy unchanged without analysing other country sources.

    Call only after count, metadata and chronology use has been authorized for
    every assigned Swedish dataset. Native occurrence reconciliation precedes
    the same per-sample decision owner used by the source-wide producer.
    """
    samples = {
        row["sample_id"]: row
        for source in evidence.rows("samples")
        if (row := source.payload()).get("country_code") == "SE"
    }
    if not samples:
        raise ValueError("Assigned Swedish screen has no source samples")
    identities = sorted(samples)
    accounting = source_accounting(evidence, identities, quality_sample_ids=identities)
    tokens = native_tokens(evidence, samples)
    seen: set[str] = set()
    projected_seen: set[str] = set()
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for source in evidence.rows("observations"):
        observation = source.payload()
        identity = observation.get("sample_id")
        if not isinstance(identity, str) or identity not in samples:
            continue
        validate_observation_projection(observation, projected_seen)
        observation_token(observation, tokens, seen)
        record = accounting.observation(source)
        counts[identity]["observations"] += 1
        if record["count_status"] == "count_candidate":
            counts[identity]["count_candidate_observations"] += 1
            if (
                source_element_status(
                    observation.get("source_element"),
                    observation.get("source_element_type"),
                )
                == "source_label_pollen"
            ):
                counts[identity]["pollen_count_observations"] += 1
    if seen != tokens.keys():
        raise ValueError("Swedish screen does not cover its native occurrences")
    owners = dict(evidence.selected_owner_statuses)
    decisions = []
    for identity in identities:
        sample_source = accounting.indexes["samples"][identity]
        decisions.append(
            sample_screen_decision(
                accounting.sample(sample_source),
                observation_counts=counts[identity],
                source_locator=sample_source.locator(),
                source_owner_status=owners.get(samples[identity]["dataset_id"]),
                require_source_owner=bool(evidence.owner_files),
            )
        )
    evidence.assert_unchanged()
    return {"sample_decisions": decisions}
