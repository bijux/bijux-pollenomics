"""Compare historical and current screening on one identified SVAR export."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any


def compare_screening(
    historical: Sequence[Sequence[object]],
    selected: Sequence[Mapping[str, object]],
    accounting: Mapping[str, Any],
) -> dict[str, object]:
    """Compare occurrences without returning source names, identifiers or geometry."""
    expected_selected: list[str] = []
    expected_excluded: list[tuple[int, str]] = []
    identities: set[str] = set()
    for index, item in enumerate(historical):
        if (
            len(item) != 3
            or type(item[0]) is not int
            or item[0] != index
            or not isinstance(item[1], str)
            or not item[1].strip()
            or item[1] in identities
            or type(item[2]) is not bool
        ):
            raise ValueError("Historical source occurrence identity is invalid")
        identity = item[1]
        identities.add(identity)
        if item[2]:
            expected_selected.append(identity)
        else:
            expected_excluded.append((index, identity))

    observed_selected = [row.get("lake_id") for row in selected]
    observed_excluded: list[tuple[object, object]] = []
    reasons: Counter[str] = Counter()
    for row in accounting["screening_exclusions"]:
        fields = row["source_fields"]
        identity = fields.get("sjoid") or fields.get("record_id")
        observed_excluded.append((row["source_feature_index"], identity))
        reasons[row["reason_code"]] += 1
    if (
        observed_selected != expected_selected
        or observed_excluded != expected_excluded
        or accounting["source_lake_count"] != len(historical)
        or accounting["screening_eligible_lake_count"] != len(expected_selected)
        or accounting["screening_excluded_lake_count"] != len(expected_excluded)
        or dict(sorted(reasons.items()))
        != accounting["screening_exclusion_reason_counts"]
    ):
        raise ValueError("Historical and current screening occurrences differ")
    return {
        "source_feature_count": len(historical),
        "screened_feature_count": len(expected_selected),
        "excluded_feature_count": len(expected_excluded),
        "exclusion_reasons": dict(sorted(reasons.items())),
        "selected_occurrences_match": True,
        "excluded_occurrences_match": True,
    }
