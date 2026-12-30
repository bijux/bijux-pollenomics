"""Qualify pollen records against unique registry-lake owners."""

from collections import Counter
from collections.abc import Sequence

from bijux_pollenomics.collection.contracts.models import ContextPointRecord

from ..models import _SvarLakeRecord
from .matching import _registry_pollen_match_role


def qualify_pollen_lake_owners(
    lakes: Sequence[_SvarLakeRecord], points: Sequence[ContextPointRecord]
) -> tuple[tuple[tuple[str, ContextPointRecord], ...], dict[str, int]]:
    """Admit only direct, unambiguous matches; name-only context is not ownership."""
    qualified = []
    counts: Counter[str] = Counter()
    for point in points:
        matches = {
            lake.lake_registry_id
            for lake in lakes
            if _registry_pollen_match_role(lake, point) == "direct_lake_evidence"
        }
        if len(matches) == 1:
            qualified.append((next(iter(matches)), point))
            counts["qualified_records"] += 1
        elif matches:
            counts["ambiguous_records"] += 1
        else:
            counts["unmatched_records"] += 1
    return tuple(qualified), dict(sorted(counts.items()))
