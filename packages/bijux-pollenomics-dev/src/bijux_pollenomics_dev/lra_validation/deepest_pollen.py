"""Conditional deepest-detection possibilities for incomplete source series."""

from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import json
import math
from pathlib import Path
from typing import Any, cast

MAX_DEEPEST_BATCH = 1024


@dataclass(frozen=True)
class DeepestPossibilities:
    """Attainable sample indices, plus a possible no-detection outcome."""

    positions: tuple[int, ...]
    no_detection: bool
    first_reported_positive: int | None
    earlier_unknowns: tuple[int, ...]
    sample_ids: tuple[str, ...] | None = None

    @property
    def candidate_sample_ids(self) -> tuple[str, ...] | None:
        """Return source identities when the depth axis is attached."""
        if self.sample_ids is None:
            return None
        return tuple(self.sample_ids[index] for index in self.positions)

    @property
    def earlier_unknown_sample_ids(self) -> tuple[str, ...] | None:
        """Return unresolved cells that precede the first reported positive."""
        if self.sample_ids is None:
            return None
        return tuple(self.sample_ids[index] for index in self.earlier_unknowns)


def deepest_possibilities(
    states: tuple[bool | None, ...],
    *,
    minimum_unknown_positives: int = 0,
    maximum_unknown_positives: int | None = None,
) -> DeepestPossibilities:
    """Find attainable first positives in deepest-first binary completions.

    Null cells are independently completable absent explicit caller-provided
    bounds on the number of positive nulls. Those cardinality bounds must come
    from an admissible external constraint; they are not inferred from NISP
    totals or a detection limit. A detected depth is not a dated event.
    """
    if any(value is not None and type(value) is not bool for value in states):
        raise ValueError("States must be observed positive, observed zero or unknown")
    unknowns = states.count(None)
    maximum = (
        unknowns if maximum_unknown_positives is None else maximum_unknown_positives
    )
    if (
        type(minimum_unknown_positives) is not int
        or type(maximum) is not int
        or not 0 <= minimum_unknown_positives <= maximum <= unknowns
    ):
        raise ValueError("Unknown-positive cardinality bounds are invalid")
    first = next((i for i, value in enumerate(states) if value is True), None)
    limit = len(states) if first is None else first
    candidates = []
    for i, value in enumerate(states[:limit]):
        if value is None:
            later_unknown = states[i + 1 :].count(None)
            if max(minimum_unknown_positives, 1) <= min(maximum, 1 + later_unknown):
                candidates.append(i)
    if first is not None:
        later_unknown = states[first + 1 :].count(None)
        if minimum_unknown_positives <= min(maximum, later_unknown):
            candidates.append(first)
    no_detection = first is None and minimum_unknown_positives == 0
    return DeepestPossibilities(
        positions=tuple(candidates),
        no_detection=no_detection,
        first_reported_positive=first,
        earlier_unknowns=tuple(i for i in range(limit) if states[i] is None),
    )


def retained_depth_diagnostics(
    raw: bytes, expected_sha256: str
) -> dict[str, dict[str, DeepestPossibilities]]:
    """Consume a hash-bound readiness report without promoting any refusal."""
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Readiness source identity differs")
    report: dict[str, Any] = json.loads(raw)
    return _depth_diagnostics(report)


def _depth_diagnostics(
    report: dict[str, Any],
    *,
    checker: str | None = None,
) -> dict[str, dict[str, DeepestPossibilities]]:
    """Calculate conditional outcomes from an already selected readiness report."""
    if report.get("schema_version") != "neotoma-source-first-observed-readiness.v1":
        raise ValueError("Unexpected readiness source schema")
    attempts = report["attempts"]
    if any(
        row["status"] != "refused"
        or row["event"] is not None
        or row["estimator_invoked"] is not False
        for row in attempts
    ):
        raise ValueError("Readiness refusals are not preserved")
    results: dict[str, dict[str, DeepestPossibilities]] = {}
    pending_requests: list[dict[str, object]] = []
    for site in report["sites"]:
        site_id = site["site_id"]
        if site_id in results:
            raise ValueError("Duplicate site identity")
        samples = site["sample_universe"]
        ids = [row["sample_id"] for row in samples]
        depths = [row["source_depth"] for row in samples]
        if (
            len(set(ids)) != len(ids)
            or any(
                isinstance(d, bool)
                or not isinstance(d, (int, float))
                or not math.isfinite(d)
                for d in depths
            )
            or len(set(depths)) != len(depths)
        ):
            raise ValueError("Sample identities and finite depths must be unique")
        ordered = [
            row["sample_id"]
            for row in sorted(
                samples, key=lambda row: row["source_depth"], reverse=True
            )
        ]
        outcomes: dict[str, DeepestPossibilities] = {}
        for inventory in site["feature_sample_inventories"]:
            variable = inventory["variable_id"]
            if variable in outcomes:
                raise ValueError("Duplicate variable inventory")
            rows = inventory["rows"]
            if [row["sample_id"] for row in rows] != ordered:
                raise ValueError("Inventory rows do not match the unique depth axis")
            states: list[bool | None] = []
            for row in rows:
                observation = row["observation"]
                if observation is None:
                    states.append(None)
                    continue
                count = observation["source_value"]
                if (
                    observation["sample_id"] != row["sample_id"]
                    or observation["variable_id"] != variable
                    or observation["source_unit"] != "NISP"
                    or observation["unit_family"] != "count"
                    or type(count) is not int
                    or count < 0
                ):
                    raise ValueError(
                        "Native pollen count ownership or value is invalid"
                    )
                states.append(count > 0)
            decoded = tuple(states)
            if checker is None:
                result = deepest_possibilities(decoded)
            else:
                result, request = _prepare_checked_deepest(decoded)
                pending_requests.append(request)
            outcomes[variable] = replace(result, sample_ids=tuple(ordered))
        results[site_id] = outcomes
    expected_attempts = {
        (site, variable, profile)
        for site, variables in results.items()
        for variable in variables
        for profile in ("native_default", "named_calibrated_alternative")
    }
    attempt_keys = [
        (row["site_id"], row["variable_id"], row["chronology_profile"])
        for row in attempts
    ]
    if (
        len(attempt_keys) != len(set(attempt_keys))
        or set(attempt_keys) != expected_attempts
    ):
        raise ValueError(
            "Readiness attempt roster does not match the source inventories"
        )
    if checker is not None:
        for offset in range(0, len(pending_requests), MAX_DEEPEST_BATCH):
            _check_deepest_batch(
                pending_requests[offset : offset + MAX_DEEPEST_BATCH], checker
            )
    return results


def _validated_source_readiness(repository: Path) -> dict[str, Any]:
    """Reconstruct and check the retained readiness source and custody."""
    from bijux_pollenomics_dev.lra_validation.neotoma_first_observed import (
        build_neotoma_first_observed,
    )
    from bijux_pollenomics_dev.source_completion.propagation.neotoma_exports import (
        validate_retained_readiness,
    )

    readiness = cast(dict[str, Any], build_neotoma_first_observed(repository))
    validate_retained_readiness(repository, readiness)
    return readiness


def source_depth_report(
    repository: Path, *, checker: str | None = None
) -> dict[str, Any]:
    """Reconstruct the named source roster and expose the conditional depth results.

    Source identity and export custody are checked by the existing readiness
    producer. The additional retained-custody comparison binds its complete
    result to the independently retained report. Neither establishes ecological
    absence, an accepted taxon mapping, or a dated first-observed event.
    """
    readiness = _validated_source_readiness(repository)
    results = _depth_diagnostics(readiness, checker=checker)
    sites = []
    for site in readiness["sites"]:
        names = {
            attempt["variable_id"]: attempt["source_reported_name"]
            for attempt in readiness["attempts"]
            if attempt["site_id"] == site["site_id"]
        }
        depths = {
            sample["sample_id"]: sample["source_depth"]
            for sample in site["sample_universe"]
        }
        variables = []
        for variable, result in results[site["site_id"]].items():
            candidates = result.candidate_sample_ids
            if candidates is None or result.sample_ids is None:
                raise ValueError("Source sample identities are unavailable")
            variables.append(
                {
                    "variable_id": variable,
                    "source_reported_name": names[variable],
                    "candidate_samples": [
                        {
                            "sample_id": sample,
                            "source_depth": depths[sample],
                            "witness_positive_unknown_sample_ids": (
                                [sample]
                                if sample in (result.earlier_unknown_sample_ids or ())
                                else []
                            ),
                        }
                        for sample in candidates
                    ],
                    "no_detection_witness_positive_unknown_sample_ids": (
                        [] if result.no_detection else None
                    ),
                    "no_detection_possible": result.no_detection,
                    "earlier_unknown_sample_ids": result.earlier_unknown_sample_ids,
                    "unresolved_before_reported_positive": (
                        len(result.earlier_unknowns)
                        if result.first_reported_positive is not None
                        else None
                    ),
                    "first_reported_positive_sample_id": (
                        None
                        if result.first_reported_positive is None
                        else result.sample_ids[result.first_reported_positive]
                    ),
                }
            )
        sites.append({"site_id": site["site_id"], "variables": variables})
    return {
        "source_identity": readiness["source_identity"],
        "assumptions": "Independent binary completion of unreported cells in descending source-depth order; no detection is an additional outcome where attainable. Each witness makes the listed unknown sample cells positive and every other unknown cell zero.",
        "checker": {
            "status": "not requested" if checker is None else "accepted",
            "variables_checked": (
                0 if checker is None else sum(len(site) for site in results.values())
            ),
        },
        "limitations": "Conditional depth diagnostic only; source depth units are not asserted, the 256 source-readiness refusals remain, and no dated event, taxonomic admission or ecological absence is inferred. Checker execution does not authenticate the executable or establish the source-to-state mapping.",
        "sites": sites,
    }


def main() -> None:
    """Write the reconstructed source-bound depth diagnostic as JSON to stdout."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="Pollenomics repository root")
    parser.add_argument(
        "--checker", help="Caller-supplied deepest-detection checker executable"
    )
    args = parser.parse_args()
    print(
        json.dumps(
            source_depth_report(args.repository.resolve(), checker=args.checker),
            indent=2,
        )
    )


def _prepare_checked_deepest(
    states: tuple[bool | None, ...],
) -> tuple[DeepestPossibilities, dict[str, object]]:
    """Bind the complete checker request to a represented depth series."""
    result = deepest_possibilities(states)
    values = [0 if value is None else 2 if value else 1 for value in states]
    expected = [*result.positions, *([len(states)] if result.no_detection else [])]
    witnesses = [
        [
            bool(value) if value is not None else index == i
            for i, value in enumerate(states)
        ]
        for index in expected
    ]
    request = {
        "values": values,
        "expected": expected,
        "witnesses": witnesses,
        "resolutionIndices": list(result.earlier_unknowns),
        "resolution": {
            "reported": result.first_reported_positive,
            "unknown": len(result.earlier_unknowns),
        },
    }
    return result, request


def _check_deepest_batch(requests: list[dict[str, object]], checker: str) -> None:
    import subprocess

    if not requests or len(requests) > MAX_DEEPEST_BATCH:
        raise ValueError(
            "Deepest-detection batch must contain between one and 1024 requests"
        )
    process = subprocess.run(
        [checker],
        input=json.dumps(requests).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    if (process.returncode, process.stdout) != (
        0,
        b"complete-resolution-batch-accepted\n",
    ):
        raise ValueError(
            "Formal deepest-detection batch checker refused a series, witnesses or resolution indices"
        )


def checked_deepest_possibilities(
    states: tuple[bool | None, ...], checker: str
) -> DeepestPossibilities:
    """Check one unrestricted completion against the governed checker.

    Source identity and chronology remain separate obligations.
    """
    import subprocess

    result, request = _prepare_checked_deepest(states)
    process = subprocess.run(
        [checker],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    if (process.returncode, process.stdout) != (0, b"complete-resolution-accepted\n"):
        raise ValueError(
            "Formal deepest-detection checker refused the decoded series, witnesses or resolution indices"
        )
    return result


def checked_deepest_possibilities_batch(
    series: tuple[tuple[bool | None, ...], ...], checker: str
) -> tuple[DeepestPossibilities, ...]:
    """Check a bounded group of complete series without partial results."""
    if not series or len(series) > MAX_DEEPEST_BATCH:
        raise ValueError(
            "Deepest-detection batch must contain between one and 1024 requests"
        )
    prepared = tuple(_prepare_checked_deepest(states) for states in series)
    _check_deepest_batch([request for _, request in prepared], checker)
    return tuple(result for result, _ in prepared)


def checked_bounded_deepest_possibilities(
    states: tuple[bool | None, ...],
    checker: str,
    *,
    minimum_unknown_positives: int = 0,
    maximum_unknown_positives: int | None = None,
) -> DeepestPossibilities:
    """Check explicit unknown-positive cardinality assumptions with Lean.

    The bounds count positive unknown cells, not grains, and must be justified
    by the caller. No bound is inferred from missing source values or existing
    NISP counts. This is a conditional finite depth statistic, not an event or
    a claim that source records satisfy the assumption. Earlier unknowns refer
    to the original source cells, even if a bound logically resolves them.
    """
    import subprocess

    result = deepest_possibilities(
        states,
        minimum_unknown_positives=minimum_unknown_positives,
        maximum_unknown_positives=maximum_unknown_positives,
    )
    maximum = (
        states.count(None)
        if maximum_unknown_positives is None
        else maximum_unknown_positives
    )
    request = {
        "values": [0 if value is None else 2 if value else 1 for value in states],
        "expected": [
            *result.positions,
            *([len(states)] if result.no_detection else []),
        ],
        "minimum": minimum_unknown_positives,
        "maximum": maximum,
    }
    process = subprocess.run(
        [checker],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError(
            "Formal bounded deepest-detection checker refused the decoded series"
        )
    return result


if __name__ == "__main__":
    main()
