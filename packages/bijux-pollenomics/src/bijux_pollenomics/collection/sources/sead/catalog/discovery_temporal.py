"""Temporal posture for discovery sites without linked chronology."""

from .....core.temporal_semantics import build_temporal_semantics


def unresolved_discovery_semantics(site_id: str) -> dict[str, object]:
    """Describe one source site without asserting a numeric interval."""
    return build_temporal_semantics(
        source_family="sead",
        evidence_class="sead_site_inventory",
        precision_posture="no_linked_numeric_chronology",
        comparability_posture="unresolved",
        time_start_bp=None,
        time_end_bp=None,
        summary_label="Chronology unresolved in repository sources",
        comparison_note=(
            "This site remains discoverable but cannot participate in numeric time filtering "
            "until linked chronology is available."
        ),
        provenance_locator=f"site/{site_id}",
        uncertainty_notes=("No linked numeric SEAD chronology was captured.",),
    ).as_dict()
