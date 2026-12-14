"""Check which source age bands occur in every longest separated chain."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics_dev.lra_validation.depth_chronology import (
    Band,
    order_certificate,
    retained_alternative_evidence,
)

SOURCE_PATH = Path("docs/report/propagation/source-first-observed/report.json")
SOURCE_SHA256 = "9d399326f4c9a476df31a062a7f97aeb9f97570dbbf0477449e29d840c75cb45"


def necessity_requests(bands: tuple[Band, ...]) -> tuple[dict[str, Any], ...]:
    """Build one checked-deletion request per depth-ordered source band.

    Equal bands are refused because the Lean checker represents age bounds,
    while this reader reports sample identities.
    """
    ordered = tuple(sorted(bands, key=lambda row: row.depth))
    if len(ordered) < 3 or len(ordered) > 200:
        raise ValueError("necessity needs 3 to 200 comparable source bands")
    if len({(row.lower, row.upper) for row in ordered}) != len(ordered):
        raise ValueError("duplicate age bands do not identify distinct samples")
    whole = order_certificate(ordered)
    if not whole.optimality_proved:
        raise ValueError("the full chain and hitting bounds do not meet")
    encoded = [{"lower": row.lower, "upper": row.upper} for row in ordered]
    requests = []
    for index in range(len(ordered)):
        reduced = order_certificate(ordered[:index] + ordered[index + 1 :])
        if not reduced.optimality_proved:
            raise ValueError("a deletion chain and hitting bound do not meet")
        requests.append(
            {
                "bands": encoded,
                "targetIndex": index,
                "wholeIndices": list(whole.chain),
                "wholeTicks": list(whole.hitting_ticks),
                "reducedIndices": list(reduced.chain),
                "reducedTicks": list(reduced.hitting_ticks),
                "needed": len(reduced.chain) < len(whole.chain),
            }
        )
    return tuple(requests)


def check_necessity(request: dict[str, Any], checker: Path) -> bool:
    """Submit one represented band and its witnesses to a trusted checker."""
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request, separators=(",", ":")).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    if (result.returncode, result.stdout) == (0, b"accepted\n"):
        return True
    if (result.returncode, result.stdout) == (1, b"rejected\n"):
        return False
    raise ValueError("depth necessity checker failed")


def retained_necessity(repository: Path, site_id: str, checker: Path) -> dict[str, Any]:
    """Check every comparable band; retain refused source samples separately."""
    source = repository / SOURCE_PATH
    if source.is_symlink():
        raise ValueError("chronology readiness report must be a regular file")
    evidence = retained_alternative_evidence(
        source.read_bytes(), SOURCE_SHA256, site_id
    )
    bands = evidence.bands
    requests = necessity_requests(bands)
    if not all(check_necessity(request, checker) for request in requests):
        raise ValueError("a depth necessity certificate was rejected")
    samples = [
        {
            "sample_id": band.sample_id,
            "claim_id": band.claim_id,
            "depth": str(band.depth),
            "lower_bp": band.lower,
            "upper_bp": band.upper,
            "status": "in_every_maximum"
            if request["needed"]
            else "absent_from_some_maximum",
            "maximum_without_sample": len(request["reducedIndices"]),
        }
        for band, request in zip(bands, requests, strict=True)
    ]
    return {
        "site_id": site_id,
        "collection_unit_id": evidence.collection_unit_id,
        "chronology_id": evidence.chronology_id,
        "comparable_source_age_types": list(evidence.comparable_source_age_types),
        "comparable_source_age_units": list(evidence.comparable_source_age_units),
        "age_band_unit": "years BP",
        "depth_unit": None,
        "source_path": SOURCE_PATH.as_posix(),
        "source_sha256": SOURCE_SHA256,
        "comparable_count": len(bands),
        "refused_sample_ids": list(evidence.refused_sample_ids),
        "maximum_chain_length": len(requests[0]["wholeIndices"]),
        "samples": samples,
        "checker_status": "accepted_by_caller_supplied_checker",
        "limitations": (
            "The results concern strict separation of the represented marginal "
            "age bands, not a posterior chronology or a probability over chains. "
            "Absent from some maximum does not distinguish sometimes from never. "
            "Source acquisition, the Python identity mapping and the supplied "
            "checker are not authenticated by the theorem. The retained report "
            "does not specify a depth unit; depths are used only for ordering."
        ),
    }


def main() -> None:
    """Print the source-bound site comparison using a supplied checker."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("site_id", help="Exact Neotoma site identity")
    parser.add_argument("checker", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            retained_necessity(args.repository, args.site_id, args.checker), indent=2
        )
    )


if __name__ == "__main__":
    main()
