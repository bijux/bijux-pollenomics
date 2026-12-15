"""Source-wide, bounded joint-withdrawal results with explicit refusal."""

import json
from pathlib import Path

from .joint_withdrawal import JointWithdrawalLimit, _joint_request, maximum_joint_loss
from .temporal_support import SOURCE_HASHES, _check_interval_batch, retained


def retained_joint_loss_population(
    root: Path, budget: int, checker: Path
) -> dict[str, object]:
    """Check every eligible retained site once, preserving work-limit refusals."""
    source = retained(root)
    rosters = source["claim_rosters"]
    source_ids = source["site_source_ids"]
    if set(rosters) != set(source_ids) or len(set(source_ids.values())) != len(
        source_ids
    ):
        raise ValueError("Retained site identity roster differs or is ambiguous")
    # Validate the budget even when the source contains no eligible claim rows.
    maximum_joint_loss((), budget)
    requests: list[dict[str, object]] = []
    entries: list[dict[str, object]] = []
    for site in sorted(rosters, key=lambda key: source_ids[key]):
        claims = rosters[site]
        entry: dict[str, object] = {
            "site_uuid": site,
            "source_site_id": source_ids[site],
            "eligible_claim_count": len(claims),
        }
        if not claims:
            entry["status"] = "no_eligible_claims"
        else:
            try:
                result = maximum_joint_loss(claims, budget)
            except JointWithdrawalLimit:
                entry["status"] = "work_limit_refused"
            else:
                requests.append(_joint_request(claims, result))
                entry.update(
                    status="checked",
                    maximum_lost_years=len(result.lost_years),
                    pointwise_vulnerable_years=result.pointwise_vulnerable,
                    withdrawn_claim_ids=list(result.withdrawn),
                    lost_years_bp=list(result.lost_years),
                    candidates_examined=result.candidates_examined,
                )
        entries.append(entry)
    if requests:
        _check_interval_batch(
            requests, checker, "SEAD joint withdrawal population checker refused"
        )
    return {
        "source_sha256": dict(SOURCE_HASHES),
        "budget": budget,
        "site_count": len(entries),
        "checked_site_count": sum(entry["status"] == "checked" for entry in entries),
        "work_limit_refused_site_count": sum(
            entry["status"] == "work_limit_refused" for entry in entries
        ),
        "no_eligible_claims_site_count": sum(
            entry["status"] == "no_eligible_claims" for entry in entries
        ),
        "sites": entries,
        "limitations": (
            "Checked results are conditional on captured source identities, host "
            "encoding and the executable. Refused sites have no certified result. "
            "Recorded support does not establish occupation or source authenticity."
        ),
    }


def main() -> None:
    """Emit a source-bound population account as JSON."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="Pollenomics repository root")
    parser.add_argument("--budget", type=int, required=True, help="Withdrawal budget")
    parser.add_argument("--checker", type=Path, required=True, help="Trusted checker")
    args = parser.parse_args()
    print(
        json.dumps(
            retained_joint_loss_population(
                args.repository.resolve(), args.budget, args.checker.resolve()
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
