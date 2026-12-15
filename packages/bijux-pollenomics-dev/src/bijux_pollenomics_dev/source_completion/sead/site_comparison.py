"""Compare retained SEAD record support across named source sites."""

from __future__ import annotations

import argparse
from itertools import combinations
import json
from pathlib import Path
from typing import Any

from .temporal_support import SOURCE_HASHES, _check_interval_batch, retained


def _intersection(
    left: list[tuple[int, int]], right: list[tuple[int, int]]
) -> list[tuple[int, int]]:
    """Intersect sorted, disjoint closed phases without filling their gaps."""
    result: list[tuple[int, int]] = []
    i = j = 0
    while i < len(left) and j < len(right):
        lo = max(left[i][0], right[j][0])
        hi = min(left[i][1], right[j][1])
        if lo <= hi:
            result.append((lo, hi))
        if left[i][1] < right[j][1]:
            i += 1
        else:
            j += 1
    return result


def compare_site_support(
    repository: Path, source_site_ids: tuple[str, ...], *, checker: Path | None = None
) -> dict[str, Any]:
    """Compare exact support labels; missing or unsupported sites stay explicit."""
    if (
        len(source_site_ids) < 2
        or any(not isinstance(site, str) or not site for site in source_site_ids)
        or len(set(source_site_ids)) != len(source_site_ids)
    ):
        raise ValueError("At least two distinct nonempty SEAD source site IDs required")
    source = retained(repository)
    identities = {
        source_id: site for site, source_id in source["site_source_ids"].items()
    }
    missing = [site for site in source_site_ids if site not in identities]
    unsupported = [
        site
        for site in source_site_ids
        if site in identities and not source["sites"][identities[site]]["phases"]
    ]
    available = {
        site: source["sites"][identities[site]]["phases"]
        for site in source_site_ids
        if site not in missing and site not in unsupported
    }
    pairwise = []
    requests: list[dict[str, object]] = []
    for left, right in combinations(available, 2):
        phases = _intersection(available[left], available[right])
        pairwise.append({"source_site_ids": [left, right], "common_phases_bp": phases})
        requests.append(
            {"left": available[left], "right": available[right], "reported": phases}
        )
    common = None
    if not missing and not unsupported:
        common = list(available[source_site_ids[0]])
        for site in source_site_ids[1:]:
            previous = common
            common = _intersection(previous, available[site])
            requests.append(
                {"left": previous, "right": available[site], "reported": common}
            )
    if checker is not None and requests:
        _check_interval_batch(
            requests, checker, "SEAD common support checker refused intersections"
        )
    return {
        "intersection_check": ("checked" if requests else "no comparisons")
        if checker is not None
        else "not requested",
        "source_site_ids": list(source_site_ids),
        "source_sha256": dict(SOURCE_HASHES),
        "sites": [
            {
                "source_site_id": site,
                "site_uuid": identities.get(site),
                "phases_bp": available.get(site),
                "status": (
                    "missing"
                    if site in missing
                    else "unsupported"
                    if site in unsupported
                    else "supported"
                ),
            }
            for site in source_site_ids
        ],
        "missing_source_site_ids": missing,
        "unsupported_source_site_ids": unsupported,
        "pairwise": pairwise,
        "common_phases_bp": common,
        "common_witness_bp": common[0][0] if common else None,
        "limitations": (
            "Shared closed integer BP labels describe record support, not realized "
            "events or simultaneous occupation. Source admission and identity are assumed."
        ),
    }


def main() -> None:
    """Emit a reproducible comparison for explicitly named source sites."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checker", type=Path)
    parser.add_argument("repository", type=Path)
    parser.add_argument("source_site_ids", nargs="+")
    args = parser.parse_args()
    print(
        json.dumps(
            compare_site_support(
                args.repository, tuple(args.source_site_ids), checker=args.checker
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
