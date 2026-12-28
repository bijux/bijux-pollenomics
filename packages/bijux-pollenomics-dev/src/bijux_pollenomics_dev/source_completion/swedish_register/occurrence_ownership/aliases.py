"""Report explicit conditional owner hypotheses without merging source records."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .check import resolved_owner_count
from .source_frame import SourceFrame


def alias_report(
    frame: SourceFrame,
    hypotheses: Mapping[str, tuple[str, str | None]] | None = None,
) -> dict[str, Any]:
    """Count conditional hypotheses while retaining every declared occurrence.

    A supplied group is a caller hypothesis, not evidence of physical identity.
    Unresolved and contradictory occurrences remain distinct and uncounted as
    confirmed independent owners.
    """
    keys = [f"neotoma:dataset:{item.dataset_id}" for item in frame.occurrences]
    selected = (
        dict(hypotheses)
        if hypotheses is not None
        else {key: ("unresolved", None) for key in keys}
    )
    summary = resolved_owner_count(keys, selected)
    rows = [
        {
            "source_occurrence": key,
            "source_manifest_sha256": frame.manifest_sha256,
            "capture_status": item.capture_status,
            "hypothesis_status": selected[key][0],
            "conditional_group": selected[key][1],
        }
        for key, item in zip(keys, frame.occurrences, strict=True)
    ]
    return {
        "interpretation": "conditional_hypotheses_not_verified_physical_identity",
        "occurrences": rows,
        "summary": summary,
    }
