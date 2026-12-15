"""Identify source claims required by every minimum support cover."""

from dataclasses import dataclass
from pathlib import Path

from .claim_cover import ClaimCover, minimum_cover
from .temporal_support import Claim


@dataclass(frozen=True)
class Necessity:
    """A claim decision and an alternative cover or uncovered-tick witness."""

    identity: str
    required: bool
    alternative: ClaimCover
    uncovered_tick: int | None


def _first_missing(
    original: tuple[tuple[int, int], ...], remaining: tuple[tuple[int, int], ...]
) -> int | None:
    for lo, hi in original:
        cursor = lo
        for left, right in remaining:
            if right < cursor:
                continue
            if left > cursor:
                return cursor
            cursor = right + 1
            if cursor > hi:
                break
        if cursor <= hi:
            return cursor
    return None


def cover_necessity(
    claims: tuple[Claim, ...],
) -> tuple[ClaimCover, tuple[Necessity, ...]]:
    """Compare each claim's deletion with an actual minimum source cover.

    A deletion is required if it loses support or forces a larger cover. An
    optional claim carries a same-size alternative cover without that claim.
    The result concerns source support, not events or occupation.
    """
    baseline = minimum_cover(claims)
    chosen = {claim.identity for claim in baseline.selected}
    decisions = []
    for claim in claims:
        if claim.identity not in chosen:
            decisions.append(Necessity(claim.identity, False, baseline, None))
            continue
        others = tuple(item for item in claims if item.identity != claim.identity)
        alternative = minimum_cover(others)
        missing = _first_missing(baseline.phases, alternative.phases)
        required = missing is not None or len(alternative.selected) > len(
            baseline.selected
        )
        if not required and len(alternative.selected) != len(baseline.selected):
            raise ValueError("Alternative cover contradicts minimum cardinality")
        decisions.append(Necessity(claim.identity, required, alternative, missing))
    return baseline, tuple(decisions)


def check_cover_necessity(
    claims: tuple[Claim, ...],
    baseline: ClaimCover,
    decisions: tuple[Necessity, ...],
    checker: Path,
) -> None:
    """Check one complete set of decisions against a caller-trusted executable."""
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
        _check_interval_batch,
        _require_bp_intervals,
    )

    minimum_cover(claims)
    if not claims and baseline != ClaimCover((), (), ()):
        raise ValueError("Empty source requires an empty minimum cover")
    source = {claim.identity: claim for claim in claims}
    if (
        len(source) != len(claims)
        or set(source) != {item.identity for item in decisions}
        or len(decisions) != len(claims)
    ):
        raise ValueError("Necessity decisions differ from source claim identities")
    ids = {identity: i for i, identity in enumerate(sorted(source), 1)}
    roster = [
        (ids[c.identity], (c.start, c.end))
        for c in sorted(claims, key=lambda c: (c.start, c.end, c.identity))
    ]

    def selected(
        cover: ClaimCover, omitted: str | None
    ) -> list[tuple[int, tuple[int, int]]]:
        values = list(cover.selected)
        if len({c.identity for c in values}) != len(values) or any(
            source.get(c.identity) != c or c.identity == omitted for c in values
        ):
            raise ValueError(
                "Cover identity differs from source or includes the omitted claim"
            )
        return [
            (ids[c.identity], (c.start, c.end))
            for c in sorted(values, key=lambda c: (c.start, c.end, c.identity))
        ]

    base = selected(baseline, None)
    _require_bp_intervals([item[1] for item in base])
    _require_bp_intervals(list(baseline.phases))
    requests = []
    for item in decisions:
        alt = selected(item.alternative, item.identity)
        _require_bp_intervals([row[1] for row in alt])
        _require_bp_intervals(list(item.alternative.phases))
        if type(item.required) is not bool or (
            item.uncovered_tick is not None
            and (type(item.uncovered_tick) is not int or item.uncovered_tick < 0)
        ):
            raise ValueError("Invalid necessity decision")
        if not item.required and item.uncovered_tick is not None:
            raise ValueError("Optional claim cannot have an uncovered-year witness")
        if not item.required and item.alternative.phases != baseline.phases:
            raise ValueError("Alternative does not retain the original support")
        mode = (
            1
            if item.required and item.uncovered_tick is not None
            else 0
            if item.required
            else 2
        )
        requests.append(
            {
                "roster": roster,
                "removed": ids[item.identity],
                "baseSelected": [row[1] for row in base],
                "basePhases": baseline.phases,
                "baseWitnesses": baseline.witnesses,
                "alternative": alt,
                "altPhases": item.alternative.phases,
                "altWitnesses": item.alternative.witnesses,
                "mode": mode,
                "tick": item.uncovered_tick if item.uncovered_tick is not None else 0,
            }
        )
    if requests:
        _check_interval_batch(
            requests, checker, "SEAD cover necessity checker refused certificate"
        )


def retained_site_cover_necessity(
    root: Path, source_site_id: str, checker: Path
) -> dict[str, object]:
    """Read one retained site and check all of its minimum-cover decisions."""
    from collections import defaultdict

    from .temporal_support import SOURCE_HASHES, retained

    data = retained(root)
    matches = [
        site
        for site, value in data["site_source_ids"].items()
        if value == source_site_id
    ]
    if len(matches) != 1:
        raise ValueError("SEAD source site identity is missing or ambiguous")
    site = matches[0]
    years: dict[str, list[int]] = defaultdict(list)
    for tick, identities in data["sites"][site]["support"].items():
        for identity in identities:
            years[identity].append(tick)
    claims = []
    for identity, ticks in sorted(years.items()):
        lower, upper = min(ticks), max(ticks)
        if len(ticks) != upper - lower + 1:
            raise ValueError("Source claim support is not one closed interval")
        claims.append(Claim(identity, lower, upper))
    roster = tuple(claims)
    baseline, decisions = cover_necessity(roster)
    check_cover_necessity(roster, baseline, decisions, checker)
    return {
        "site_uuid": site,
        "source_site_id": source_site_id,
        "source_sha256": dict(SOURCE_HASHES),
        "claim_count": len(roster),
        "checker_result": "accepted" if decisions else "no_claims",
        "minimum_cover_count": len(baseline.selected),
        "minimum_cover_ids": [claim.identity for claim in baseline.selected],
        "decisions": [
            {
                "claim_id": item.identity,
                "required": item.required,
                "reason": (
                    "exclusive_year"
                    if item.uncovered_tick is not None
                    else "larger_minimum_cover"
                    if item.required
                    else "alternative_minimum_cover"
                ),
                "uncovered_year_bp": item.uncovered_tick,
                "alternative_cover_count": len(item.alternative.selected),
                "alternative_claim_ids": [
                    claim.identity for claim in item.alternative.selected
                ],
            }
            for item in decisions
        ],
        "limitations": (
            "Integer years describe recorded support, not continuous occupation "
            "or realized sample ages. The caller supplies the checker and source "
            "files; source authenticity and host identity encoding remain separate."
        ),
    }
