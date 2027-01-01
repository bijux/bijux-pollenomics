"""Finite SEAD record-support diagnostics, conditional on pinned source review.

An integer year in a phase records source support, not continuous occupation.
A one-sided AD screen is conditional on provider confirmation of its meaning;
it does not admit a date or infer that independent records describe one object.
"""

from __future__ import annotations

from collections import defaultdict
import csv
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.collection.sources.sead.evidence.review.interval_sets import (
    coalesce_intervals,
)

SOURCE_HASHES = {
    "data/sead/normalized/nordic_temporal_evidence.geojson": "4baba82c1a2ede8fda974d05641ee21ff7d7e4e6ddcfddec4c85d54b8f0e2f58",
    "data/sead/normalized/nordic_environmental_sites.geojson": "d05e7f20d9a3b8a870a94570461899e4d403bae4c05dd65ca94f1120d8809bd0",
    "docs/report/source-relations/sead/interval-sets/report.json": "b2c7fe1f2e4ab7b1d331031abcc4fac9bd484d81345f463df5d3f08085a0735c",
    "docs/report/source-relations/sead/interval-sets/sites.csv": "75b37bccd76b3e523d976f754ec562d07b0b6ce6059c9676d4ec45cd4cedfacf",
    "docs/report/source-relations/sead/chronology-claim-review/claims.csv": "e3ec1cc2c01cb9addea5247a1d116b4009b436fdab9f062efcb4ffde0a9c6546",
}


@dataclass(frozen=True)
class Claim:
    """One distinct source claim and its inclusive represented BP interval."""

    identity: str
    start: int
    end: int


def _ticks(claims: tuple[Claim, ...]) -> dict[int, set[str]]:
    support: dict[int, set[str]] = defaultdict(set)
    seen: set[str] = set()
    for claim in claims:
        if (
            not isinstance(claim.identity, str)
            or not claim.identity
            or claim.identity in seen
            or type(claim.start) is not int
            or type(claim.end) is not int
            or claim.start < 0
            or claim.start > claim.end
        ):
            raise ValueError("Distinct claims with valid closed BP intervals required")
        seen.add(claim.identity)
        for year in range(claim.start, claim.end + 1):
            support[year].add(claim.identity)
    return dict(support)


def diagnostics(claims: tuple[Claim, ...]) -> dict[str, Any]:
    """Return exact coverage, individual splitting claims and equal allocations."""
    ticks = _ticks(claims)
    phases = coalesce_intervals([(c.start, c.end) for c in claims])
    gaps = [(a[1] + 1, b[0] - 1) for a, b in zip(phases, phases[1:], strict=False)]
    if ticks != {t: ticks[t] for lo, hi in phases for t in range(lo, hi + 1)}:
        raise ValueError("Coalesced phases differ from source support")
    if (
        phases
        and len(ticks) + sum(b - a + 1 for a, b in gaps)
        != phases[-1][1] - phases[0][0] + 1
    ):
        raise ValueError("Covered and gap cardinalities differ from the hull")
    credit = {claim.identity: Fraction(0) for claim in claims}
    exclusive = dict.fromkeys(credit, 0)
    for supporters in ticks.values():
        for identity in supporters:
            credit[identity] += Fraction(1, len(supporters))
            exclusive[identity] += len(supporters) == 1
    if sum(credit.values(), Fraction(0)) != len(ticks):
        raise ValueError("Equal support allocation does not conserve coverage")
    splits: list[tuple[str, int, int, int]] = []
    screened = 0
    for lo, hi in phases:
        if hi - lo < 2:
            continue
        candidates = {
            next(iter(ticks[t])) for t in range(lo + 1, hi) if len(ticks[t]) == 1
        }
        screened += bool(candidates)
        for identity in sorted(candidates):
            surviving = coalesce_intervals(
                [
                    (c.start, c.end)
                    for c in claims
                    if c.identity != identity and c.start <= hi and c.end >= lo
                ]
            )
            remaining = [
                (max(lo, a), min(hi, b)) for a, b in surviving if a <= hi and b >= lo
            ]
            if len(remaining) > 1:
                splits.append((identity, lo, hi, sum(b - a + 1 for a, b in remaining)))
    return {
        "phases": phases,
        "gaps": gaps,
        "support": ticks,
        "credit": credit,
        "exclusive": exclusive,
        "splits": splits,
        "screened_phases": screened,
    }


def from_screen(
    phases: list[tuple[int, int]], label: str, year_ad: int
) -> dict[str, object] | None:
    """Conditional inclusive AD From screen; unsupported qualifiers are withheld."""
    if label != "From" or type(year_ad) is not int:
        return None
    if any(
        type(lo) is not int or type(hi) is not int or lo > hi for lo, hi in phases
    ) or any(
        right[0] <= left[1] + 1 for left, right in zip(phases, phases[1:], strict=False)
    ):
        raise ValueError("SEAD support phases must be sorted, valid and disjoint")
    bound = 1950 - year_ad
    compatible = [(lo, min(hi, bound)) for lo, hi in phases if lo <= bound]
    return {
        "bound_bp": bound,
        "compatible": compatible,
        "bound_supported": any(lo <= bound <= hi for lo, hi in phases),
        "other_compatible": any(lo <= min(hi, bound - 1) for lo, hi in phases),
        "excluded": any(hi > bound for lo, hi in phases),
        "context_only": True,
    }


def checked_from_screen(
    phases: list[tuple[int, int]], label: str, year_ad: int, checker: Path
) -> dict[str, object] | None:
    """Check represented phase intersections with a caller-trusted Lean build."""
    return checked_from_screens([(phases, label, year_ad)], checker)[0]


def checked_from_screens(
    inputs: list[tuple[list[tuple[int, int]], str, int]], checker: Path
) -> list[dict[str, object] | None]:
    """Check represented phases; empty support supplies no executable witness."""
    results = []
    request: list[dict[str, int | bool]] = []
    checked_rows: list[tuple[dict[str, object], int, list[dict[str, int | bool]]]] = []
    for phases, label, year_ad in inputs:
        result = from_screen(phases, label, year_ad)
        results.append(result)
        if (result is None) == (label == "From" and type(year_ad) is int):
            raise ValueError("SEAD one-sided qualifier admission differs")
        if result is None:
            continue
        bound = 1950 - year_ad
        rows = [
            {
                "lo": lo,
                "hi": hi,
                "bound": bound,
                "compatible": lo <= bound,
                "compatibleHi": min(hi, bound) if lo <= bound else 0,
                "boundSupported": lo <= bound <= hi,
                "otherCompatible": lo < bound,
                "excluded": hi > bound,
            }
            for lo, hi in phases
        ]
        request.extend(rows)
        checked_rows.append((result, bound, rows))
    if request:
        process = subprocess.run(
            [str(checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            timeout=30,
            check=False,
        )
        if (process.returncode, process.stdout) != (0, b"accepted\n"):
            raise ValueError("SEAD one-sided phase checker refused")
    for result, bound, rows in checked_rows:
        compatible = result.get("compatible")
        expected = {
            "bound_bp": bound,
            "compatible": [
                (row["lo"], row["compatibleHi"]) for row in rows if row["compatible"]
            ],
            "bound_supported": any(row["boundSupported"] for row in rows),
            "other_compatible": any(row["otherCompatible"] for row in rows),
            "excluded": any(row["excluded"] for row in rows),
            "context_only": True,
        }
        if (
            result != expected
            or type(result.get("bound_bp")) is not int
            or any(
                type(result.get(key)) is not bool
                for key in (
                    "bound_supported",
                    "other_compatible",
                    "excluded",
                    "context_only",
                )
            )
            or not isinstance(compatible, list)
            or any(
                not isinstance(pair, tuple)
                or len(pair) != 2
                or any(type(value) is not int for value in pair)
                for pair in compatible
            )
        ):
            raise ValueError("SEAD one-sided result differs from checked phases")
    return results


def _require_bp_intervals(intervals: list[tuple[int, int]]) -> None:
    if not isinstance(intervals, list) or any(
        not isinstance(pair, tuple)
        or len(pair) != 2
        or any(type(value) is not int for value in pair)
        or pair[0] < 0
        or pair[0] > pair[1]
        for pair in intervals
    ):
        raise ValueError("SEAD interval bounds must be valid integer BP pairs")


def _check_interval_batch(
    request: list[dict[str, object]] | dict[str, object], checker: Path, refusal: str
) -> None:
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError(refusal)


def check_interval_sets(
    inputs: list[tuple[list[tuple[int, int]], list[tuple[int, int]]]], checker: Path
) -> None:
    """Check native coalesced phases against sorted, represented source bounds."""
    if not inputs:
        raise ValueError("SEAD interval checking requires a nonempty site roster")
    request: list[dict[str, object]] = []
    for intervals, phases in inputs:
        for group in (intervals, phases):
            _require_bp_intervals(group)
        request.append({"intervals": sorted(intervals), "phases": phases})
    _check_interval_batch(
        request, checker, "SEAD interval checker refused native phases"
    )


def check_gap_cardinalities(
    inputs: list[tuple[list[tuple[int, int]], list[tuple[int, int]], int, int, int]],
    checker: Path,
) -> None:
    """Check represented support, gap and span counts for a site roster."""
    if not inputs:
        raise ValueError("SEAD gap checking requires a nonempty site roster")
    request: list[dict[str, object]] = []
    for phases, reported_gaps, covered, gap_years, hull in inputs:
        for group in (phases, reported_gaps):
            _require_bp_intervals(group)
        if any(
            type(value) is not int or value < 0 for value in (covered, gap_years, hull)
        ):
            raise ValueError("SEAD cardinalities must be nonnegative integers")
        request.append(
            {
                "phases": phases,
                "reportedGaps": reported_gaps,
                "covered": covered,
                "gapYears": gap_years,
                "hull": hull,
            }
        )
    _check_interval_batch(request, checker, "SEAD gap checker refused native counts")


def _source(root: Path, path: str) -> bytes:
    data = (root / path).read_bytes()
    if sha256(data).hexdigest() != SOURCE_HASHES[path]:
        raise ValueError(f"SEAD retained source digest differs: {path}")
    return data


def retained(
    root: Path,
    *,
    interval_checker: Path | None = None,
    gap_checker: Path | None = None,
    cover_checker: Path | None = None,
    withdrawal_checker: Path | None = None,
    split_checker: Path | None = None,
    single_split_checker: Path | None = None,
    credit_checker: Path | None = None,
    grouped_credit_checker: Path | None = None,
    bounds_checker: Path | None = None,
    withdrawal_budgets: tuple[int, ...] = (1,),
) -> dict[str, Any]:
    """Bind retained inventories and optionally check them with trusted checkers."""
    import io

    blobs = {path: _source(root, path) for path in SOURCE_HASHES}
    temporal = json.loads(
        blobs["data/sead/normalized/nordic_temporal_evidence.geojson"]
    )
    sites = json.loads(blobs["data/sead/normalized/nordic_environmental_sites.geojson"])
    review = json.loads(
        blobs["docs/report/source-relations/sead/interval-sets/report.json"]
    )
    site_rows = list(
        csv.DictReader(
            io.StringIO(
                blobs[
                    "docs/report/source-relations/sead/interval-sets/sites.csv"
                ].decode()
            )
        )
    )
    claim_rows = list(
        csv.DictReader(
            io.StringIO(
                blobs[
                    "docs/report/source-relations/sead/chronology-claim-review/claims.csv"
                ].decode()
            )
        )
    )
    claims = {r["chronology_claim_id"]: r for r in claim_rows}
    if len(claims) != len(claim_rows):
        raise ValueError("Duplicate source claim identity")
    sites_by_uuid = {
        x["properties"]["site_uuid"]: x["properties"] for x in sites["features"]
    }
    if len(sites_by_uuid) != len(sites["features"]):
        raise ValueError("Duplicate source site")
    grouped: dict[str, list[Claim]] = defaultdict(list)
    seen: set[str] = set()
    for feature in temporal["features"]:
        p = feature["properties"]
        site = p["site_uuid"]
        ids = p["temporal_semantics"]["chronology_claim_ids"]
        if site not in sites_by_uuid or not ids or len(ids) != p["record_count"]:
            raise ValueError("Source feature ownership differs")
        for identity in ids:
            r = claims[identity]
            if (
                identity in seen
                or not identity.startswith(f"sead:{site}:")
                or r["chronology_eligibility"] != "eligible"
                or r["captured_bp_endpoints"]
                != f"{p['time_start_bp']};{p['time_end_bp']}"
            ):
                raise ValueError("Source claim ownership or bounds differ")
            seen.add(identity)
            grouped[site].append(Claim(identity, p["time_start_bp"], p["time_end_bp"]))
    if seen != {
        k for k, v in claims.items() if v["chronology_eligibility"] == "eligible"
    }:
        raise ValueError("Eligible claim roster differs")
    computed = {site: diagnostics(tuple(grouped[site])) for site in sites_by_uuid}
    site_source_ids = {row["site_uuid"]: row["source_site_id"] for row in site_rows}
    if (
        len(site_source_ids) != len(site_rows)
        or set(site_source_ids) != set(computed)
        or len(set(site_source_ids.values())) != len(site_rows)
        or any(not source_id for source_id in site_source_ids.values())
    ):
        raise ValueError("Site inventory identities differ")
    for row in site_rows:
        actual = computed[row["site_uuid"]]
        if [list(x) for x in actual["phases"]] != json.loads(row["phases_json"]) or [
            list(x) for x in actual["gaps"]
        ] != json.loads(row["gaps_json"]):
            raise ValueError("Retained phases or gaps differ from record support")
    if (
        review["input_hashes"]["temporal_geojson_sha256"]
        != SOURCE_HASHES["data/sead/normalized/nordic_temporal_evidence.geojson"]
    ):
        raise ValueError("Native review temporal source differs")
    if interval_checker is not None:
        check_interval_sets(
            [
                (
                    [(claim.start, claim.end) for claim in grouped[site]],
                    computed[site]["phases"],
                )
                for site in sorted(sites_by_uuid)
            ],
            interval_checker,
        )
    if gap_checker is not None:
        checks = []
        for site in sorted(sites_by_uuid):
            site_result = computed[site]
            phases = site_result["phases"]
            gaps = sum(hi - lo + 1 for lo, hi in site_result["gaps"])
            hull = phases[-1][1] - phases[0][0] + 1 if phases else 0
            checks.append(
                (phases, site_result["gaps"], len(site_result["support"]), gaps, hull)
            )
        check_gap_cardinalities(checks, gap_checker)
    claim_covers = {}
    if cover_checker is not None:
        from bijux_pollenomics_dev.source_completion.sead.claim_cover import (
            check_claim_covers,
            minimum_cover,
        )

        cover_inputs = [
            (tuple(grouped[site]), minimum_cover(tuple(grouped[site])))
            for site in sorted(sites_by_uuid)
        ]
        if any(
            list(cover.phases) != computed[site]["phases"]
            for site, (_, cover) in zip(
                sorted(sites_by_uuid), cover_inputs, strict=True
            )
        ):
            raise ValueError("Claim cover phases differ from retained support")
        check_claim_covers(cover_inputs, cover_checker)
        claim_covers = {
            site: cover
            for site, (_, cover) in zip(
                sorted(sites_by_uuid), cover_inputs, strict=True
            )
        }
    withdrawals = {}
    if withdrawal_checker is not None:
        from bijux_pollenomics_dev.source_completion.sead.claim_withdrawal import (
            check_withdrawals,
        )

        ordered_sites = sorted(sites_by_uuid)
        checked = check_withdrawals(
            [
                (tuple(grouped[site]), computed[site]["support"])
                for site in ordered_sites
            ],
            withdrawal_budgets,
            withdrawal_checker,
        )
        withdrawals = dict(zip(ordered_sites, checked, strict=True))
    phase_splits = {}
    if split_checker is not None:
        from bijux_pollenomics_dev.source_completion.sead.phase_split import (
            check_phase_splits,
        )

        ordered_sites = sorted(sites_by_uuid)
        checked_splits = check_phase_splits(
            [
                (
                    tuple(grouped[site]),
                    computed[site]["support"],
                    computed[site]["phases"],
                )
                for site in ordered_sites
            ],
            split_checker,
        )
        phase_splits = dict(zip(ordered_sites, checked_splits, strict=True))
    if single_split_checker is not None:
        from bijux_pollenomics_dev.source_completion.sead.single_split import (
            check_single_splits,
        )

        check_single_splits(
            [
                (
                    tuple(grouped[site]),
                    computed[site]["support"],
                    computed[site]["phases"],
                    computed[site]["splits"],
                )
                for site in sorted(sites_by_uuid)
            ],
            single_split_checker,
        )
    coverage_bounds = {}
    grouped_credits = {}
    if (
        credit_checker is not None
        or grouped_credit_checker is not None
        or bounds_checker is not None
    ):
        from bijux_pollenomics_dev.source_completion.sead.coverage_credit import (
            CoverageAccount,
            check_coverage_bounds,
            check_coverage_credits,
            check_grouped_coverage_credits,
        )

        ordered_sites = sorted(sites_by_uuid)
        accounts = [
            CoverageAccount(
                tuple(grouped[site]),
                computed[site]["support"],
                computed[site]["phases"],
                computed[site]["credit"],
            )
            for site in ordered_sites
        ]
        if credit_checker is not None:
            check_coverage_credits(accounts, credit_checker)
        if grouped_credit_checker is not None:
            checked_groups = check_grouped_coverage_credits(
                accounts, grouped_credit_checker
            )
            grouped_credits = dict(zip(ordered_sites, checked_groups, strict=True))
        if bounds_checker is not None:
            checked_bounds = check_coverage_bounds(accounts, bounds_checker)
            coverage_bounds = dict(zip(ordered_sites, checked_bounds, strict=True))
    one_sided = []
    from_inputs = []
    from_claim_ids = []
    for row in claim_rows:
        if (
            row["uncertainty_label"] != "From"
            or row["claim_type"] != "dendrochronology"
        ):
            continue
        if (
            row["reviewed_age_basis"] != "ad_calendar_year_open_ended_from_context"
            or row["chronology_eligibility"] != "refused"
            or row["propagation_eligibility"] != "refused"
        ):
            raise ValueError("One-sided source admission differs")
        site = row["chronology_claim_id"].split(":")[1]
        item = (
            computed[site]["phases"],
            row["uncertainty_label"],
            int(row["native_year_values"]),
        )
        decision = from_screen(*item)
        from_inputs.append(item)
        one_sided.append(decision)
        from_claim_ids.append(row["chronology_claim_id"])
    return {
        "sites": computed,
        "claim_rosters": {site: tuple(grouped[site]) for site in sites_by_uuid},
        "claim_covers": claim_covers,
        "pointwise_withdrawals": withdrawals,
        "phase_splits": phase_splits,
        "single_split_checked": single_split_checker is not None,
        "grouped_credit_checked": grouped_credit_checker is not None,
        "grouped_credits": grouped_credits,
        "coverage_credit_checked": credit_checker is not None
        or grouped_credit_checker is not None
        or bounds_checker is not None,
        "coverage_bounds": coverage_bounds,
        "from": one_sided,
        "from_inputs": from_inputs,
        "from_claim_ids": from_claim_ids,
        "site_source_ids": site_source_ids,
        "feature_count": len(temporal["features"]),
        "eligible_claim_count": len(seen),
    }


def retained_site_claims(
    root: Path, source_site_id: str
) -> tuple[str, tuple[Claim, ...]]:
    """Return one source-bound site identity and its captured eligible claim roster."""
    data = retained(root)
    matches = [
        site
        for site, value in data["site_source_ids"].items()
        if value == source_site_id
    ]
    if len(matches) != 1:
        raise ValueError("SEAD source site identity is missing or ambiguous")
    site: str = matches[0]
    roster: tuple[Claim, ...] = data["claim_rosters"][site]
    return site, roster
