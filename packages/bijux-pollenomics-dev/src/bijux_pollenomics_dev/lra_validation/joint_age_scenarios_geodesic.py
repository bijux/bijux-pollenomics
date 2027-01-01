"""Verify a distinct geodesic propagation epoch against retained joint-age evidence.

The retained v1 report and its original source owner remain unchanged. This
finite synthetic account checks current v2 behavior; it does not establish
historical/current execution equivalence or empirical chronology validity.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
import hashlib
import inspect
import json
import os
from pathlib import Path
from typing import Any, cast

from bijux_pollenomics.analysis.propagation.candidates import (
    CandidatePropagationScenario,
)
from bijux_pollenomics.analysis.propagation.network import (
    PropagationCandidate,
    evaluate_propagation_pair,
)
from bijux_pollenomics_dev.ci.formal import gate
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.lra_validation import joint_age_scenarios as historical
from bijux_pollenomics_dev.lra_validation import propagation_challenge

# The original geodesic account retains its reviewed source identities.
GEODESIC_REFERENCE_PINS = {
    **historical.PINS,
    historical.DEV
    + "propagation_challenge.py": "9a6f8cda188fccc20d15f33158a89f8556fada2556202c47ab1f9d66aba97861",
    historical.PROP
    + "network/models.py": "0fa5d3bb461cd5d87d2bd9266a607864d2b94b79fa0b4b8f575ea40350f1da89",
    historical.PROP
    + "candidates/rules.py": "e446e8c1c1788f3d9d3361ba8a3b0b816baaecdf9036d982c17e97ceb015cd1a",
    historical.PROP
    + "network/service.py": "4792bb716328d9f76cf474f05dcdac7f40e9a339f54ec2e37e77a601d6e81ed9",
    historical.PROP
    + "network/evaluation.py": "e29264df2b5d88c9eaea092cb791b0be079827512085e132dc08f0be871dae86",
    historical.PROP
    + "network/identity.py": "ca85e5f230a85ad53260ddd84a7f79ed78102873e21352711f2f4aa761cf46d3",
    historical.PROP
    + "network/pairs.py": "6e3bee55a58cfa931d29e6bd2f85528b860c88916dbf515e41c4b3a8a9ff0158",
    historical.PROP
    + "network/geodesic_pairs.py": "614ab205cc704fea07661499e227a55678e493484efd1561c6690f2a3ae28f40",
    "packages/bijux-pollenomics/src/bijux_pollenomics/core/geospatial/distance.py": "ca3859f758306dee2ed0524d6af3312054e595fd533ecb2f3068df7fc0629a7e",
    historical.DEV
    + "joint_age_scenarios.py": "713a6d95f15d467011ae66c9a3c625e0ea717210b5b806df76342ff7ecdc68a9",
}
# Current pair search and identity admission preserve the supported endpoint ledger.
# The retained synthetic account is checked independently before the finite age proof.
CURRENT_PAIR_SEARCH_PINS = {
    historical.PROP
    + "network/identity.py": "2779d5fccc3291c1cf0259c83168d69abf52fd694fd15702500463fbb3b069b5",
    historical.PROP
    + "network/models.py": "f3a29a8a663775f26a739e6c58b12bbbb476ed3355ecdb68558fcea213d1e27a",
    historical.PROP
    + "network/pairs.py": "ba31a4deea26a396c36e621b9d505196b91ce0b286763b537e081586f5dc48a6",
    historical.PROP
    + "network/reconciliation.py": "099978a8e86b240563a5bb40a246af30831be09a15be4a9989e054eec3fe9126",
}
CURRENT_EVENT_INPUT_PINS = {
    historical.PROP
    + "event_estimation.py": "44756f7e8b6f290c752c9652b81ab474e5f0faf1bed49cc82d1d0514184d053a"
}
# The current account uses resolvable source links; the historical pin above
# remains the identity of the original scientific account.
CURRENT_DOCUMENTATION_PINS = {
    historical.REPORT
    + "README.md": "ef412618215856e27aa643316300c63171fce942ec316d797386e00f998da82b"
}
GEODESIC_PINS = (
    GEODESIC_REFERENCE_PINS
    | CURRENT_PAIR_SEARCH_PINS
    | CURRENT_EVENT_INPUT_PINS
    | CURRENT_DOCUMENTATION_PINS
)

CURRENT_REPORT_SHA256 = (
    "cc06bc416f7db6fb4fff02688528d42c77760c57449a14f5f1a534b6f8293438"
)
DECISION_FIELDS = (
    "candidate_status",
    "reason_code",
    "directional_arrow_allowed",
    "distance_km_unrounded",
    "minimum_lag_years",
    "maximum_lag_years",
    "shared_location",
    "cross_border",
)


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _snapshot(root: Path) -> dict[str, bytes]:
    data = {name: (root / name).read_bytes() for name in GEODESIC_PINS}
    if any(
        hashlib.sha256(data[name]).hexdigest() != digest
        for name, digest in GEODESIC_PINS.items()
    ):
        raise ValueError("geodesic source epoch differs")
    return data


def _pair(row: dict[str, Any]) -> tuple[str, str]:
    return row["source_event_id"], row["target_event_id"]


def compare_report_epochs(
    old: dict[str, Any], current: dict[str, Any]
) -> dict[str, Any]:
    """Compare every source pair, preserving versioned membership transitions."""
    before = old["scenarios"]
    after = current["scenarios"]
    if len(before) != 16 or len(after) != 16:
        raise ValueError("propagation scenario roster differs")
    transitions: list[dict[str, Any]] = []
    reviewed = 0
    for first, second in zip(before, after, strict=True):
        if first["scenario"] != second["scenario"]:
            raise ValueError("propagation scenario identity differs")
        old_rows = {_pair(row["output"]): row for row in first["complete_pair_ledger"]}
        new_rows = {_pair(row["output"]): row for row in second["complete_pair_ledger"]}
        if (
            len(old_rows) != 56
            or len(new_rows) != 56
            or old_rows.keys() != new_rows.keys()
        ):
            raise ValueError("propagation pair roster differs")
        if {_pair(row) for row in first["directed_candidates"]} != {
            _pair(row) for row in second["directed_candidates"]
        }:
            raise ValueError("propagation directed candidate roster differs")
        for pair in sorted(old_rows):
            left, right = old_rows[pair], new_rows[pair]
            if left["independent_expectation"] != right[
                "independent_expectation"
            ] or any(
                left["output"].get(field) != right["output"].get(field)
                for field in DECISION_FIELDS
            ):
                raise ValueError("propagation represented pair decision differs")
            reviewed += 1
            if left["network_membership"] != right["network_membership"]:
                transitions.append(
                    {
                        "scenario": first["scenario"],
                        "source_event_id": pair[0],
                        "target_event_id": pair[1],
                        "historical": left["network_membership"],
                        "geodesic": right["network_membership"],
                    }
                )
    if (
        reviewed != 896
        or len(transitions) != 24
        or any(
            (row["historical"], row["geodesic"])
            != ("evaluated", "outside_search_envelope")
            for row in transitions
        )
    ):
        raise ValueError("propagation network-membership transitions differ")
    return {"pair_ledger_entries": reviewed, "membership_transitions": transitions}


def inspect_geodesic_source(root: Path, checker: Path) -> dict[str, Any]:
    """Check finite shared ages using a receipt-bound audited checker build."""
    root = root.resolve(strict=True)
    checker = checker.resolve(strict=True)
    if root != gate.ROOT.resolve():
        raise ValueError("formal gate belongs to another checkout")
    build = gate._owned_root(checker.parents[3])
    if checker != build / ".lake/build/bin/joint-age-scenario-checker":
        raise ValueError("joint-age checker path differs from the audited build")
    gate.validate_audit_receipt(root / "formal", build)
    gate.validate_checker_loader_environment(build, os.environ)
    historical._check_owners(root)
    account_path = root / historical.DEV / "joint_age_scenarios_geodesic.py"
    if (
        Path(inspect.getsourcefile(inspect_geodesic_source) or "").resolve()
        != account_path.resolve()
    ):
        raise ValueError("geodesic account owner differs")
    account_bytes = account_path.read_bytes()
    data = _snapshot(root)
    checker_sha = hashlib.sha256(checker.read_bytes()).hexdigest()
    old = json.loads(data[historical.REPORT + "report.json"])
    current = cast(
        dict[str, Any],
        propagation_challenge.build_propagation_challenge(geodesic_coverage=True),
    )
    if hashlib.sha256(_canonical(current)).hexdigest() != CURRENT_REPORT_SHA256:
        raise ValueError("geodesic producer report differs")
    comparison = compare_report_epochs(old, current)
    named = {spec[0]: historical._event(spec) for spec in propagation_challenge._EVENTS}
    names = {name: event.event_id for name, event in named.items()}
    events = {event.event_id: event for event in named.values()}
    if len(named) != 8 or len(events) != 8:
        raise ValueError("synthetic event identities differ")
    if (named["boundary-fi"].younger_bp, named["boundary-fi"].older_bp) != (
        5480,
        5520,
    ) or (named["outside-dk"].younger_bp, named["outside-dk"].older_bp) != (
        5550,
        5650,
    ):
        raise ValueError("synthetic uncertain source intervals changed")
    if any(
        event.younger_bp != event.older_bp
        for name, event in named.items()
        if name not in {"boundary-fi", "outside-dk"}
    ):
        raise ValueError("a supposedly fixed source age is an interval")
    order = sorted(events)
    indices = {event: index for index, event in enumerate(order)}
    selected = [
        row
        for row in current["scenarios"]
        if (
            row["scenario"]["maximum_distance_km"],
            row["scenario"]["maximum_lag_years"],
        )
        == (100.0, 100.0)
    ]
    if len(selected) != 1:
        raise ValueError("reference policy differs")
    source_edges = [_pair(row) for row in selected[0]["directed_candidates"]]
    if len(source_edges) != 14 or len(set(source_edges)) != 14:
        raise ValueError("reference edge roster differs")
    edges = [
        {"source": indices[a], "target": indices[b], "admitted": True}
        for a, b in source_edges
    ]
    paths, possible, path_receipt = historical._path_control()
    cases: list[dict[str, Any]] = []
    decisions: Counter[str] = Counter()
    decision_digest = hashlib.sha256()
    for fi in range(5480, 5521):
        for dk in range(5550, 5651):
            ages = {key: int(event.younger_bp) for key, event in events.items()}
            ages[names["boundary-fi"]], ages[names["outside-dk"]] = fi, dk
            points = {
                key: replace(event, younger_bp=ages[key], older_bp=ages[key])
                for key, event in events.items()
            }
            for limit in (50, 100):
                policy = CandidatePropagationScenario(
                    f"synthetic-joint-{limit}", 100, limit
                )
                active: list[tuple[str, str]] = []
                for a, b in source_edges:
                    result = evaluate_propagation_pair(
                        points[a], points[b], scenario=policy
                    )
                    allowed = (
                        isinstance(result, PropagationCandidate)
                        and result.directional_arrow_allowed
                    )
                    if allowed != (0 < ages[a] - ages[b] <= limit):
                        raise ValueError("represented shared-age decision differs")
                    decision_digest.update(
                        _canonical([fi, dk, limit, a, b, allowed]) + b"\n"
                    )
                    decisions["total"] += 1
                    decisions["allowed"] += int(allowed)
                    if allowed:
                        active.append((a, b))
                cases.append(
                    {
                        "ages": [ages[e] for e in order],
                        "edges": edges,
                        "limit": limit,
                        "activeCount": len(active),
                        "noIncomingCount": len(set(order) - {b for _, b in active}),
                    }
                )
    if len(cases) != 8282 or decisions != {"total": 115948, "allowed": 67792}:
        raise ValueError("represented shared-age roster differs")
    historical._send(checker, cases, paths, possible)
    historical._check_owners(root)
    gate.validate_audit_receipt(root / "formal", build)
    if (
        _snapshot(root) != data
        or account_path.read_bytes() != account_bytes
        or hashlib.sha256(checker.read_bytes()).hexdigest() != checker_sha
    ):
        raise ValueError("source epoch or checker changed during replay")
    return {
        "schema_version": "joint-age-geodesic-synthetic-account.v1",
        "source_pins": GEODESIC_PINS,
        "reference_geodesic_pair_source_sha256": GEODESIC_REFERENCE_PINS[
            historical.PROP + "network/pairs.py"
        ],
        "current_pair_search_pins": CURRENT_PAIR_SEARCH_PINS,
        "account_sha256": hashlib.sha256(account_bytes).hexdigest(),
        "retained_report_sha256": historical.PINS[historical.REPORT + "report.json"],
        "geodesic_report_canonical_sha256": CURRENT_REPORT_SHA256,
        "checker_sha256": checker_sha,
        "checker_binding": "audited_formal_build_receipt",
        "formal_build_receipt_sha256": hashlib.sha256(
            (build / ".formal-gate-build.json").read_bytes()
        ).hexdigest(),
        "formal_audit_receipt_sha256": hashlib.sha256(
            (build / ".formal-gate-audits.json").read_bytes()
        ).hexdigest(),
        "age_scenarios": len(cases) // 2,
        "policy_cases": len(cases),
        "pair_decisions": dict(decisions),
        "pair_decision_field": "directional_arrow_allowed",
        "ledger_compared_fields": list(DECISION_FIELDS),
        "source_hashing": "before_and_after_not_atomic",
        "decision_sha256": decision_digest.hexdigest(),
        "case_sha256": hashlib.sha256(_canonical(cases)).hexdigest(),
        "path": path_receipt,
        "comparison": comparison,
        "scope": "finite fabricated shared-age support; no empirical chronology, general epoch equivalence or atomic source snapshot",
    }


def main() -> None:
    """Write one bounded synthetic account below an absent artifacts directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.repository.resolve(strict=True)
    destination = require_absent_artifact_output(root, args.output)
    account = inspect_geodesic_source(root, args.checker)
    destination.mkdir()
    (destination / "account.json").write_text(
        json.dumps(account, sort_keys=True, indent=2, default=str) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
