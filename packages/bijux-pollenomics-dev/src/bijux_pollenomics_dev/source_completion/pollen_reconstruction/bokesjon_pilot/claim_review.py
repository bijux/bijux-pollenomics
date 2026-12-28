"""Publish and check the source-bound Bökesjön claim review."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any

from ....reader_reports.scientific_limits import render_report
from .claim_withdrawal import review_withdrawals

THEOREM = "Pollenomics.PointWindowCommand.canonicalBatchCheck_sound"
FORMAL_SCOPE = (
    "For every accepted canonical witness, the represented rational has a positive "
    "denominator, the interval is ordered, and selection holds exactly when its "
    "point is inside the half-open interval. Exclusion holds exactly outside it."
)
ASSUMPTIONS = (
    "The source listing is the retained Neotoma edition and its chronology assignment "
    "and point ages are taken as reported. Taxon identity, count arithmetic, source "
    "and implementation custody, chronology accuracy, historical membership and "
    "vegetation interpretation lie outside the Lean theorem."
)
CASE_LABELS = {
    "krageholm_context_withdrawn": "Remove the Krageholm contextual citation",
    "selected_assignment_withdrawn": "Withdraw sample 552419’s chronology assignment",
    "outside_assignment_withdrawn": "Withdraw the outside sample 552418’s assignment",
    "two_assignments_withdrawn": "Withdraw two selected assignments",
    "all_selected_assignments_withdrawn": "Withdraw all three selected assignments",
    "shared_chronology_withdrawn": "Withdraw shared chronology 38422",
    "window_changed": "Change the window boundary",
    "valid_model_empty_selection": "Set all point ages to the excluded upper endpoint",
}


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def _formal(
    repository: Path, build: Path | None, selection: dict[str, Any]
) -> dict[str, Any]:
    result = {
        "theorem": THEOREM,
        "scope": FORMAL_SCOPE,
        "execution": "not_run",
        "selection_sha256": hashlib.sha256(_json_bytes(selection)).hexdigest(),
    }
    if build is None:
        return result
    from ....ci.formal import bokesjon_certificate

    try:
        receipt = bokesjon_certificate.issue(repository, build)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {**result, "execution": "refused"}
    dependencies = receipt["dependencies"]
    proof_sources = {
        path: digest
        for path, digest in dependencies["proof_closure"].items()
        if path.endswith(".lean") and not path.startswith("external:")
    }
    return {
        **result,
        "execution": "consumed",
        "checker_sha256": dependencies["checker_sha256"],
        "checker_source_sha256": proof_sources,
        "lean_version": dependencies["toolchain"]["version"],
        "build_receipt_sha256": receipt["build_receipt_sha256"],
        "audit_receipt_sha256": receipt["audit_receipt_sha256"],
        "execution_receipt_sha256": hashlib.sha256(_json_bytes(receipt)).hexdigest(),
        "checked_contribution_result_sha256": receipt["result_sha256"],
        "trust": receipt["trust"],
    }


def build_review(
    repository: Path, *, formal_build: Path | None = None
) -> dict[str, Any]:
    """Qualify the one published claim with real native and optional Lean checks."""
    review = review_withdrawals(repository)
    return {
        "schema_version": "bokesjon-three-taxon-claim-review.v1",
        **review,
        "formal": _formal(
            repository,
            formal_build,
            {
                "scope": review["scope"],
                "original_sample_ids": review["historical_result"]["sample_ids"],
            },
        ),
    }


def render_review(review: dict[str, Any]) -> str:
    """Expose the scope, prior result, live controls and formal receipt to readers."""
    scope = review["scope"]
    historical = review["historical_result"]
    formal = review["formal"]
    source = scope["source"]
    taxa = list(scope["taxon_ids"])
    lower, upper = scope["point_age_window_cal_bp_half_open"]
    lines = [
        "# Bökesjön three-taxon count and evidence withdrawal",
        "",
        f"The retained Neotoma dataset {scope['dataset_id']} reports "
        f"**{historical['grains']}** {' / '.join(taxa)} pollen grains for three "
        f"Bökesjön samples whose reported chronology {scope['chronology_id']} "
        f"point ages fall in [{lower}, {upper}) cal BP.",
        "",
        f"The [pilot report]({historical['publication']}) "
        "retains the published three-sample result. This review reopens its source "
        "and tests what happens to current support when evidence is withdrawn.",
        "",
        f"Source bytes at `{source['path']}` ({source['size']} bytes, "
        f"SHA-256 `{source['sha256']}`) identify the retained edition. "
        "The [public core source notice](../../../../data/neotoma/raw/bokesjon-core-sources/README.md) "
        "credits Neotoma, the European Pollen Database, Marie-José Gaillard-Lemdahl "
        "and Anna-Kari Trondman.",
        "",
        "Required evidence is the Bökesjön site/dataset mapping, retained taxon "
        "observations, shared chronology, per-sample age assignments and "
        "the declared half-open window. Krageholm is contextual.",
        "",
        f"| Sample | Point age (cal BP) | {' | '.join(taxa)} | Grains |",
        f"| --- | ---: | {' | '.join(['---:'] * len(taxa))} | ---: |",
    ]
    for row in historical["rows"]:
        counts = " | ".join(str(row["counts"][taxon]) for taxon in taxa)
        lines.append(
            f"| {row['sample_id']} | {row['point_age_cal_bp']} | {counts} | {row['grains']} |"
        )
    lines.extend(
        [
            "",
            "The controls replay only the indicated change on a copy. The original "
            "observations and published record remain available. Unresolved "
            "eligibility requires reassessment of the complete claim even when "
            "the three selected IDs happen to be unchanged.",
            "",
            "Birch majority is a separate claim about at least one eligible sample. "
            "Each named sample with Betula exceeding half of its three-taxon count "
            "is sufficient on its own. All witnesses share the same chronology. "
            "The 769-grain claim requires the entire original selection.",
            "",
            "| Control | Original claim | Named eligible rows | Grains of named rows | Birch majority support |",
            "| --- | --- | --- | ---: | --- |",
        ]
    )
    for key, label in CASE_LABELS.items():
        outcome = review["controls"][key]
        selected = outcome["selected_sample_ids"]
        if selected:
            roster = ", ".join(map(str, selected))
        else:
            roster = {
                "assessed_empty": "Assessed empty",
                "some_eligibility_unresolved": "No known eligible rows (eligibility unresolved)",
                "chronology_unavailable": "Unavailable",
            }[outcome["selection_status"]]
        grains = outcome["named_subset_grains"]
        birch = outcome["birch_majority_in_at_least_one_eligible_sample"]
        ids = birch["supporting_sample_ids"]
        witness = birch["status"].replace("_", " ")
        if ids:
            witness += f" ({', '.join(map(str, ids))})"
        disposition = outcome["original_count"].replace("_", " ")
        lines.append(
            f"| {label} | {disposition} | {roster} | {grains if grains is not None else '—'} | {witness} |"
        )
    lines.extend(
        [
            "",
            "The count of **478** applies to the named pair 552422 and 552421. "
            "When the shared chronology is unavailable, those two samples still "
            "have that observed count and their window eligibility cannot be assessed.",
            "",
            "## Conditional formal support",
            "",
            f"Theorem `{formal['theorem']}`. {formal['scope']}",
            "",
            f"Runtime certificate status is **{formal['execution'].replace('_', ' ')}**. "
            "This status concerns consumption by this report of the original "
            "52-sample age batch. A build, named axiom audit or CI shadow "
            "check alone supplies no runtime status. The withdrawal and changed "
            "window controls receive no runtime certificate.",
            "",
            ASSUMPTIONS,
            "",
            "The [machine-readable review](claim-review.json) carries exact input "
            "identities, eligibility and per-row evidence. When consumed, it also "
            "records the checker, proof source, audit and execution receipts.",
        ]
    )
    report_path = "reports/science/pollen-reconstruction/bokesjon-pilot/claim-review.md"
    account = {
        "report_path": report_path,
        "supported_scoped_claim": "The pinned public edition reports 769 Betula, Fraxinus and Ulmus grains across the three named point-selected samples.",
        "unsupported_claim": "Historical sample membership, chronology accuracy or reconstruction of vegetation cover.",
        "actual_verification_performed": "Reopened the complete native point selection and recomputed each selected taxon count. Replayed the controls above. "
        f"Runtime certificate status is {formal['execution'].replace('_', ' ')}.",
        "concrete_reason": "The reported ages are point assignments from one chronology and supply no independent age or vegetation validation.",
        "resolver_role": "Neotoma source custodian and independent chronology or vegetation reviewer.",
        "reopening_trigger": "A revised source cohort or independent compatible age or vegetation evidence is available.",
        "cause_categories": "assumption|comparability|data",
        "consequence": "Preserve the original reported count and state exactly which current eligibility decisions require reassessment.",
        "precise_next_acceptance_route": "Run the maintained reader against the reviewed source edition, retaining exact owner, taxon and chronology identities.",
        "negative_or_refused_result": "A missing shared chronology makes all window qualification unavailable. An unresolved individual assignment prevents a complete count claim.",
        "matched_denominator": "52 point-age owners screened for the original calculation, three selected owners and 769 literal counts within the three-taxon panel.",
        "retained_evidence_paths": str(
            Path(report_path).with_name("claim-review.json")
        ),
    }
    return render_report("\n".join(lines).encode(), account).decode()


def publish_review(
    repository: Path, directory: Path, *, formal_build: Path | None = None
) -> None:
    """Write a fresh review pair from its maintained native owner."""
    review = build_review(repository, formal_build=formal_build)
    directory.mkdir()
    (directory / "claim-review.json").write_bytes(_json_bytes(review))
    (directory / "claim-review.md").write_text(render_review(review), encoding="utf-8")


def verify_review(
    repository: Path, directory: Path, *, formal_build: Path | None = None
) -> None:
    """Reopen both products and refuse stale scope, results, or checker receipts."""
    review = build_review(repository, formal_build=formal_build)
    if (
        (directory / "claim-review.json").read_bytes() != _json_bytes(review)
        or (directory / "claim-review.md").read_text(encoding="utf-8")
        != render_review(review)
        or (formal_build is not None and review["formal"]["execution"] != "consumed")
    ):
        raise ValueError(
            "Bökesjön claim review differs from the current source and checker"
        )


def main() -> None:
    """Publish a report or verify it against its current source and checker."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("publish", "verify"))
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--report-directory", required=True, type=Path)
    parser.add_argument("--formal-build", type=Path)
    args = parser.parse_args()
    run = publish_review if args.action == "publish" else verify_review
    run(args.repository, args.report_directory, formal_build=args.formal_build)


if __name__ == "__main__":
    main()
