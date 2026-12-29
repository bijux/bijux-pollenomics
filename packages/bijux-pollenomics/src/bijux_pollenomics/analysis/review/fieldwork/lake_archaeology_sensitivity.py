"""Review lake archaeology weight changes against the owning score policy."""

from __future__ import annotations

from collections.abc import Iterable
import csv
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.fieldwork.evidence_richness import (
    LakeEvidenceRichnessAssessment,
    LakeEvidenceRichnessReport,
    LakeEvidenceSourceAnchor,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.score_policy import (
    LakeBandSignals,
    LakeScorePolicy,
    score_aggregate,
    score_band,
    score_policy,
)
from bijux_pollenomics.core.temporal_semantics import (
    normalize_temporal_semantics_payload,
    temporal_semantics_has_numeric_interval,
)

__all__ = [
    "build_lake_archaeology_sensitivity_payload",
    "render_lake_archaeology_sensitivity_markdown",
    "write_lake_archaeology_sensitivity_csv",
    "write_lake_archaeology_sensitivity_json",
]

_ARCHAEOLOGY_PROFILES = (
    ("context_conservative", -0.04),
    ("baseline", 0.0),
    ("context_emphasis", 0.08),
)
_BLOCKED_CANDIDATE_SOURCES = frozenset(
    {"svar_registry_authority_unavailable", "svar_registry_invalid"}
)
_ARCHAEOLOGY = "archaeology_signal"


def _profile_weights(
    policy: LakeScorePolicy, offset: float
) -> tuple[tuple[str, float], ...]:
    baseline = dict(policy.components)[_ARCHAEOLOGY]
    if offset == 0:
        return policy.components
    weight = round(baseline + offset, 2)
    scale = (1.0 - weight) / (1.0 - baseline)
    return tuple(
        (name, weight if name == _ARCHAEOLOGY else original * scale)
        for name, original in policy.components
    )


def _band_inputs(
    assessment: LakeEvidenceRichnessAssessment,
    policy: LakeScorePolicy,
    weights: dict[int, float],
    *,
    raa_admitted: bool,
) -> tuple[dict[str, float], ...]:
    bands = assessment.band_scores
    if tuple(band.radius_km for band in bands) != tuple(weights):
        raise ValueError("Lake sensitivity band roster differs from the report radii")
    if any((band.raa_density_site_count is not None) != raa_admitted for band in bands):
        raise ValueError("Lake sensitivity RAÄ counts differ from the report authority")
    effective = tuple(
        policy.signals(
            assessment.candidate,
            LakeBandSignals(
                nearby_pollen=band.nearby_pollen_signal,
                human=band.human_signal,
                animal=band.animal_signal,
                archaeology=band.archaeology_signal,
                diversity=band.diversity_signal,
            ),
        )
        for band in bands
    )
    totals = tuple(score_band(signals, policy.components) for signals in effective)
    if totals != tuple(band.total_score for band in bands):
        raise ValueError(
            "Lake sensitivity baseline does not reproduce the producer bands"
        )
    if (
        score_aggregate(zip(weights, totals, strict=True), weights)
        != assessment.aggregate_score
    ):
        raise ValueError(
            "Lake sensitivity baseline does not reproduce the producer aggregate"
        )
    return effective


def _distinct_window_keys(points: Iterable[LakeEvidenceSourceAnchor]) -> list[str]:
    keys = [
        normalize_temporal_semantics_payload(point.temporal_semantics).get(
            "temporal_window_key"
        )
        for point in points
    ]
    return sorted(
        {key for key in keys if isinstance(key, str) and key and key != "unresolved"}
    )


def build_lake_archaeology_sensitivity_payload(
    report: LakeEvidenceRichnessReport,
) -> dict[str, Any]:
    """Compare archaeology weights after reproducing the declared producer scores."""
    source = report.methodology.get("candidate_source")
    tokens = {assessment.candidate.lake_token for assessment in report.assessments}
    if len(tokens) != len(report.assessments) or report.candidate_count != len(tokens):
        raise ValueError("Lake sensitivity candidate roster differs from the report")
    blocked = isinstance(source, str) and source in _BLOCKED_CANDIDATE_SOURCES
    policy = None if blocked and not tokens else score_policy(source)
    radius_weights = policy.weights_at(report.radii_km) if policy else {}
    if policy and (
        report.methodology.get("score_components") != dict(policy.components)
        or report.methodology.get("aggregate_radius_weights")
        != {str(radius): weight for radius, weight in radius_weights.items()}
    ):
        raise ValueError(
            "Lake sensitivity weights differ from the declared scoring policy"
        )
    if tokens and not any(radius_weights.values()):
        raise ValueError("Lake sensitivity requires a positively weighted radius")
    raa_authority = report.methodology.get("raa_density_authority")
    raa_admitted = (
        isinstance(raa_authority, dict) and raa_authority.get("admitted") is True
    )
    profiles = (
        {key: _profile_weights(policy, offset) for key, offset in _ARCHAEOLOGY_PROFILES}
        if policy
        else {}
    )
    profile_rows: dict[str, list[dict[str, Any]]] = {key: [] for key in profiles}
    for assessment in report.assessments:
        assert policy is not None
        inputs = _band_inputs(
            assessment, policy, radius_weights, raa_admitted=raa_admitted
        )
        temporal_context = tuple(
            point
            for point in assessment.candidate.temporal_context_points
            if temporal_semantics_has_numeric_interval(
                normalize_temporal_semantics_payload(point.temporal_semantics)
            )
        )
        sead_temporal_context = tuple(
            point
            for point in temporal_context
            if point.source_layer_key.startswith("sead")
        )
        distinct_windows = _distinct_window_keys(temporal_context)
        sead_windows = _distinct_window_keys(sead_temporal_context)
        context = {
            "lake_token": assessment.candidate.lake_token,
            "lake_label": assessment.candidate.lake_label,
            "baseline_engine_rank": assessment.aggregate_rank,
            "archaeology_signal_20km": next(
                (
                    band.archaeology_signal
                    for band in assessment.band_scores
                    if band.radius_km == 20
                ),
                None,
            ),
            "temporal_context_window_count": len(distinct_windows),
            "temporal_context_windows": "; ".join(distinct_windows),
            "temporal_context_layer_window_count": len(temporal_context),
            "sead_temporal_context_window_count": len(sead_windows),
            "sead_temporal_context_windows": "; ".join(sead_windows),
            "sead_temporal_context_layer_window_count": len(sead_temporal_context),
            "sead_temporal_context_record_count": sum(
                point.record_count for point in sead_temporal_context
            ),
        }
        for key, components in profiles.items():
            bands = tuple(
                (radius, score_band(signals, components))
                for radius, signals in zip(radius_weights, inputs, strict=True)
            )
            profile_rows[key].append(
                {
                    **context,
                    "aggregate_score": score_aggregate(bands, radius_weights),
                    "band_scores": [
                        {"radius_km": radius, "total_score": total}
                        for radius, total in bands
                    ],
                    "archaeology_weight": dict(components)[_ARCHAEOLOGY],
                }
            )

    for rows in profile_rows.values():
        rows.sort(
            key=lambda row: (
                -row["aggregate_score"],
                row["lake_label"],
                row["lake_token"],
            )
        )
        for rank, row in enumerate(rows, start=1):
            row["sensitivity_rank"] = rank
    baseline_ranks = {
        row["lake_token"]: row["sensitivity_rank"]
        for row in profile_rows.get("baseline", [])
    }
    output_rows = [
        {
            "profile_key": key,
            **row,
            "baseline_sensitivity_rank": baseline_ranks[row["lake_token"]],
            "rank_shift_from_baseline": baseline_ranks[row["lake_token"]]
            - row["sensitivity_rank"],
        }
        for key, rows in profile_rows.items()
        for row in rows
    ]
    baseline = dict(policy.components)[_ARCHAEOLOGY] if policy else None
    return {
        "schema_version": "sweden-lake-archaeology-sensitivity.v2",
        "country": report.country,
        "candidate_count": report.candidate_count,
        "candidate_source": source,
        "radius_weights": radius_weights,
        "evaluation_status": (
            "not_evaluated_source_unavailable"
            if blocked
            else "evaluated"
            if output_rows
            else "not_evaluated_no_eligible_candidates"
        ),
        "refusal_reason": report.methodology.get("refusal_reason") if blocked else None,
        "profiles": [
            {
                "profile_key": key,
                "archaeology_weight": dict(components)[_ARCHAEOLOGY],
                "weights": dict(components),
            }
            for key, components in profiles.items()
        ],
        "methodology": {
            "baseline_justification": (
                f"The {policy.candidate_source} producer declares a baseline archaeology weight of {baseline:.2f}."
                if policy
                else "The governing SVAR registry did not qualify. No archaeology profile or sensitivity rank was evaluated."
            ),
            "archaeology_signal_contract": (
                "SEAD site density contributes 0.40 inside the archaeology signal, "
                "numeric SEAD chronology 0.20, SEAD chronology overlapping nearby human "
                "aDNA 0.20, and coarse RAÄ density 0.20."
                if raa_admitted
                else "RAÄ density remains display-only because source authority is "
                "refused. The available SEAD components are renormalized to site "
                "density 0.50, numeric chronology 0.25, and chronology overlapping "
                "nearby human aDNA 0.25. No missing RAÄ value is scored as zero."
            ),
            "renormalization_rule": (
                "The alternatives subtract four or add eight percentage points to the declared "
                "baseline. Non-archaeology weights scale in proportion. The producer rounds "
                "each band and then the weighted aggregate to four decimal places."
            ),
            "decision_rule": (
                "A rank shift alone does not establish lake suitability. Check nearby SEAD "
                "records for temporal compatibility. RAÄ density alone is a discovery prompt."
                if raa_admitted
                else "RAÄ density is display-only while source authority is refused; "
                "it cannot promote a lake or support candidate ranking."
            ),
            "temporal_qualification_rule": (
                "Each sensitivity row publishes the candidate's available temporal "
                "context windows and the count of nearby numeric SEAD records. A "
                "weight change remains a static robustness check; interpretation in "
                "a particular period requires a matching SEAD context window."
            ),
            "ranking_note": (
                "Sensitivity ranks describe score order under each weight profile. The "
                "producer rank is shown separately."
            ),
        },
        "maximum_absolute_rank_shift": max(
            (abs(row["rank_shift_from_baseline"]) for row in output_rows), default=None
        ),
        "rows": output_rows,
    }


def write_lake_archaeology_sensitivity_json(
    path: Path,
    payload: dict[str, Any],
) -> None:
    """Write the complete source-policy comparison, including its band results."""
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_lake_archaeology_sensitivity_csv(
    path: Path,
    payload: dict[str, Any],
) -> None:
    """Write the comparable lake summaries for each sensitivity profile."""
    fieldnames = (
        "profile_key",
        "archaeology_weight",
        "lake_token",
        "lake_label",
        "baseline_engine_rank",
        "baseline_sensitivity_rank",
        "sensitivity_rank",
        "rank_shift_from_baseline",
        "aggregate_score",
        "archaeology_signal_20km",
        "temporal_context_window_count",
        "temporal_context_windows",
        "sead_temporal_context_window_count",
        "sead_temporal_context_record_count",
        "temporal_context_layer_window_count",
        "sead_temporal_context_windows",
        "sead_temporal_context_layer_window_count",
    )
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(payload["rows"])


def render_lake_archaeology_sensitivity_markdown(
    payload: dict[str, Any],
) -> str:
    """Render the descriptive score comparison and its authority limits."""
    methodology = payload["methodology"]
    emphasized = sorted(
        (row for row in payload["rows"] if row["profile_key"] == "context_emphasis"),
        key=lambda row: int(row["sensitivity_rank"]),
    )[:20]

    def display_archaeology(row: dict[str, Any]) -> str:
        value = row["archaeology_signal_20km"]
        return "—" if value is None else f"{value:.4f}"

    rows = "\n".join(
        f"| {row['sensitivity_rank']} | {row['lake_label']} | "
        f"{row['aggregate_score']:.4f} | {display_archaeology(row)} | "
        f"{row['sead_temporal_context_window_count']} | "
        f"{row['sead_temporal_context_layer_window_count']} | "
        f"{row['sead_temporal_context_record_count']} | "
        f"{int(row['rank_shift_from_baseline']):+d} |"
        for row in emphasized
    )
    table_rows = f"{rows}\n" if rows else "No eligible lake candidates.\n"
    movement = (
        f"**{payload['maximum_absolute_rank_shift']} ranks**."
        if payload["maximum_absolute_rank_shift"] is not None
        else "**not evaluated**: no eligible lake candidates were available."
    )
    return f"""# Sweden lake archaeology-weight sensitivity

This report isolates how much the lake shortlist changes when archaeology is
treated conservatively, at the published baseline, or with added contextual
emphasis. It does not turn nearby archaeology into proof of lake suitability.

## Baseline archaeology weight

{methodology["baseline_justification"]}

The archaeology component is itself bounded: {methodology["archaeology_signal_contract"]}
{methodology["renormalization_rule"]}

## Decision Rule

{methodology["decision_rule"]}

{methodology["temporal_qualification_rule"]}

{methodology["ranking_note"]}

The maximum absolute movement across the tested profiles is
{movement}

## Archaeology-Emphasis Top 20

| Rank | Lake | Score | Archaeology signal at 20 km | Distinct SEAD windows | SEAD layer–window observations | Numeric SEAD records | Shift from baseline |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
{table_rows}"""
