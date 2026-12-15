"""Read conditional SEAD temporal support for one retained source site."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
from typing import Any

from .temporal_support import SOURCE_HASHES, retained


def site_support(
    repository: Path,
    source_site_id: str,
    *,
    interval_checker: Path | None = None,
    window_checker: Path | None = None,
    window_bp: tuple[int, int] | None = None,
    cover_checker: Path | None = None,
    withdrawal_checker: Path | None = None,
    split_checker: Path | None = None,
    single_split_checker: Path | None = None,
    credit_checker: Path | None = None,
    grouped_credit_checker: Path | None = None,
    bounds_checker: Path | None = None,
    withdrawal_budgets: tuple[int, ...] = (1,),
) -> dict[str, Any]:
    """Describe the selected site's source support without admitting an event."""
    if window_bp is not None and (
        not isinstance(window_bp, tuple)
        or len(window_bp) != 2
        or any(type(value) is not int for value in window_bp)
        or window_bp[0] > window_bp[1]
    ):
        raise ValueError("SEAD query requires an ordered integer BP window")
    if window_checker is not None and (window_bp is None or interval_checker is None):
        raise ValueError("SEAD window checking requires a window and interval checker")
    if withdrawal_checker is None and withdrawal_budgets != (1,):
        raise ValueError("Withdrawal budgets require a trusted checker")
    source = (
        retained(
            repository,
            interval_checker=interval_checker,
            cover_checker=cover_checker,
            withdrawal_checker=withdrawal_checker,
            split_checker=split_checker,
            single_split_checker=single_split_checker,
            credit_checker=credit_checker,
            grouped_credit_checker=grouped_credit_checker,
            bounds_checker=bounds_checker,
            withdrawal_budgets=withdrawal_budgets,
        )
        if interval_checker is not None
        or cover_checker is not None
        or withdrawal_checker is not None
        or split_checker is not None
        or single_split_checker is not None
        or credit_checker is not None
        or grouped_credit_checker is not None
        or bounds_checker is not None
        else retained(repository)
    )
    matches = [
        site
        for site, source_id in source["site_source_ids"].items()
        if source_id == source_site_id
    ]
    if len(matches) != 1:
        raise ValueError("SEAD source site identity is missing or ambiguous")
    site = matches[0]
    result = source["sites"][site]
    one_sided = [
        {
            "claim_id": identity,
            "source_qualifier": source_input[1],
            "source_year_ad": source_input[2],
            **decision,
        }
        for identity, source_input, decision in zip(
            source["from_claim_ids"], source["from_inputs"], source["from"], strict=True
        )
        if identity.startswith(f"sead:{site}:")
    ]
    account = {
        "site_uuid": site,
        "source_site_id": source_site_id,
        "source_sha256": dict(SOURCE_HASHES),
        "phases_bp": result["phases"],
        "gaps_bp": result["gaps"],
        "covered_integer_years": len(result["support"]),
        "individual_withdrawal_splits": [
            {
                "claim_id": identity,
                "phase_bp": [lo, hi],
                "remaining_supported_years": remaining,
            }
            for identity, lo, hi, remaining in result["splits"]
        ],
        "claim_coverage": [
            {
                "claim_id": identity,
                "equal_credit_numerator": credit.numerator,
                "equal_credit_denominator": credit.denominator,
                "exclusive_years": result["exclusive"][identity],
            }
            for identity, credit in sorted(result["credit"].items())
        ],
        "one_sided_from_screens": one_sided,
        "limitations": (
            "Closed integer BP labels describe recorded support, not continuous "
            "occupation or realized sample ages. Equal credit is descriptive, "
            "not a probability or dating precision. A From screen is conditional "
            "on provider interpretation and remains context-only. This reader "
            "does not establish source authenticity, scientific admission, or "
            "independent review. "
            + (
                "Selected claim diagnostics use the supplied Lean checker."
                if cover_checker is not None
                or withdrawal_checker is not None
                or split_checker is not None
                or single_split_checker is not None
                or credit_checker is not None
                or grouped_credit_checker is not None
                or bounds_checker is not None
                else "Interval phases use the supplied Lean checker."
                if interval_checker is not None
                else "No Lean checker was invoked."
            )
        ),
    }
    if interval_checker is not None:
        account["interval_set_check"] = {
            "status": "checked",
            "scope": "represented source intervals and coalesced support, not occupation",
        }
    if window_bp is not None:
        younger, older = window_bp
        intersections = [
            (max(younger, lo), min(older, hi))
            for lo, hi in result["phases"]
            if lo <= older and younger <= hi
        ]
        if window_checker is not None:
            phases = list(result["phases"])
            payload = {
                "intervals": phases,
                "lower": younger,
                "upper": older,
                "reported": intersections,
            }
            try:
                checked = subprocess.run(
                    [str(window_checker)],
                    input=json.dumps(payload).encode(),
                    capture_output=True,
                    timeout=15,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                raise ValueError("SEAD window checker could not run") from error
            if (checked.returncode, checked.stdout) != (0, b"sead-window-accepted\n"):
                raise ValueError("SEAD window checker refused reported intersections")
            if result["phases"] != phases:
                raise ValueError("SEAD window phases changed during checking")
            account["window_intersection_check"] = {
                "status": "checked",
                "scope": "represented endpoints and membership, not source or checker authenticity",
            }
        account["window_support"] = {
            "window_bp": window_bp,
            "supported_intervals_bp": intersections,
            "supported_integer_years": sum(hi - lo + 1 for lo, hi in intersections),
            "status": "supported" if intersections else "no_record_support",
            "scope": "recorded support only; no event or absence inference",
        }
    if cover_checker is not None:
        cover = source["claim_covers"][site]
        account["minimum_claim_cover"] = {
            "claim_ids": [claim.identity for claim in cover.selected],
            "witnesses_bp": list(cover.witnesses),
            "scope": "conditional integer BP source support",
        }
    if withdrawal_checker is not None:
        account["pointwise_withdrawal_support"] = [
            {
                "budget": item.budget,
                "robust_phases_bp": item.robust_phases,
                "vulnerable_phases_bp": item.vulnerable_phases,
                "vulnerable_year_witnesses": [
                    {"year_bp": tick, "claim_ids": ids}
                    for tick, ids in item.vulnerable_witnesses
                ],
                "scope": "each year separately; witnesses need not be one shared withdrawal",
            }
            for item in source["pointwise_withdrawals"][site]
        ]
    if split_checker is not None:
        account["minimum_phase_splits"] = [
            {
                "phase_bp": phase,
                "status": "split_possible" if split else "no_split_possible",
                "minimum_claim_count": len(split.removed_claim_ids) if split else None,
                "withdraw_claim_ids": split.removed_claim_ids if split else (),
                "surviving_left_year_bp": split.left_year_bp if split else None,
                "missing_year_bp": split.missing_year_bp if split else None,
                "surviving_right_year_bp": split.right_year_bp if split else None,
                "scope": "joint claim withdrawal from recorded support, not a hiatus",
            }
            for phase, split in zip(
                result["phases"], source["phase_splits"][site], strict=True
            )
        ]
    if single_split_checker is not None:
        account["single_claim_split_check"] = {
            "status": "checked",
            "scope": "all retained source claims and phases; loss of support is not a hiatus",
        }
    if (
        credit_checker is not None
        or grouped_credit_checker is not None
        or bounds_checker is not None
    ):
        account["coverage_credit_check"] = {
            "status": "checked",
            "scope": "equal credit among source supporters, not event probability or dating precision",
        }
    if grouped_credit_checker is not None:
        account["grouped_coverage_credit"] = [
            {
                "interval_bp": group.interval,
                "claim_ids": group.claim_ids,
                "credit_numerator": group.credit.numerator,
                "credit_denominator": group.credit.denominator,
                "scope": "source-support allocation, not probability or dating precision",
            }
            for group in source["grouped_credits"][site]
        ]
    if bounds_checker is not None:
        account["coverage_credit_bounds"] = [
            {
                "claim_id": identity,
                "minimum_exclusive_years": low,
                "maximum_supported_years": high,
                "scope": "per-year source-support allocations, not probability or precision",
            }
            for identity, (low, high) in sorted(source["coverage_bounds"][site].items())
        ]
    return account


def main() -> None:
    """Write a retained site-support account as JSON to stdout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="Pollenomics repository root")
    parser.add_argument("source_site_id", help="Exact SEAD source site identifier")
    parser.add_argument(
        "--window-bp",
        nargs=2,
        type=int,
        metavar=("YOUNGER", "OLDER"),
        help="Query recorded support in an inclusive ordered BP window",
    )
    parser.add_argument(
        "--interval-checker", type=Path, help="Trusted Lean coalesced-interval checker"
    )
    parser.add_argument(
        "--window-checker", type=Path, help="Trusted Lean window-intersection checker"
    )
    parser.add_argument(
        "--claim-cover-checker", type=Path, help="Trusted Lean claim-cover executable"
    )
    parser.add_argument(
        "--withdrawal-checker", type=Path, help="Trusted Lean withdrawal executable"
    )
    parser.add_argument(
        "--withdrawal-budget",
        type=int,
        action="append",
        help="Maximum claim withdrawals; may be repeated",
    )
    parser.add_argument(
        "--phase-split-checker", type=Path, help="Trusted Lean phase-split executable"
    )
    parser.add_argument(
        "--single-split-checker",
        type=Path,
        help="Trusted Lean single-claim split executable",
    )
    parser.add_argument(
        "--coverage-credit-checker",
        type=Path,
        help="Trusted Lean coverage-credit executable",
    )
    parser.add_argument(
        "--grouped-credit-checker",
        type=Path,
        help="Trusted Lean grouped coverage-credit executable",
    )
    parser.add_argument(
        "--coverage-bounds-checker",
        type=Path,
        help="Trusted Lean coverage-bounds executable",
    )
    args = parser.parse_args()
    if args.window_checker is not None and (
        args.window_bp is None or args.interval_checker is None
    ):
        parser.error("--window-checker requires --window-bp and --interval-checker")
    if args.withdrawal_budget and args.withdrawal_checker is None:
        parser.error("--withdrawal-budget requires --withdrawal-checker")
    print(
        json.dumps(
            site_support(
                args.repository.resolve(),
                args.source_site_id,
                interval_checker=args.interval_checker,
                window_checker=args.window_checker,
                window_bp=(args.window_bp[0], args.window_bp[1])
                if args.window_bp is not None
                else None,
                cover_checker=args.claim_cover_checker,
                withdrawal_checker=args.withdrawal_checker,
                split_checker=args.phase_split_checker,
                single_split_checker=args.single_split_checker,
                credit_checker=args.coverage_credit_checker,
                grouped_credit_checker=args.grouped_credit_checker,
                bounds_checker=args.coverage_bounds_checker,
                withdrawal_budgets=tuple(args.withdrawal_budget or [1]),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
