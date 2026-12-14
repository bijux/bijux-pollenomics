"""Certificates for comparable source age bands, not fitted chronologies."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import subprocess


@dataclass(frozen=True)
class Band:
    """A sample identity and one closed integer-BP band at an exact depth."""

    sample_id: str
    claim_id: str
    depth: Fraction
    lower: int
    upper: int


@dataclass(frozen=True)
class RetainedAlternative:
    """One collection unit's source-bound alternative chronology panel."""

    bands: tuple[Band, ...]
    refused_sample_ids: tuple[str, ...]
    collection_unit_id: str
    chronology_id: str
    comparable_source_age_types: tuple[str, ...]
    comparable_source_age_units: tuple[str, ...]


@dataclass(frozen=True)
class GapCertificate:
    """Schedule and violated pair, indexed by increasing depth."""

    gap: int
    schedule: tuple[int, ...]
    next_gap_violation: tuple[int, int]


@dataclass(frozen=True)
class SlopeCertificate:
    """Exact slope bounds and witnesses indexed by increasing depth."""

    lower: Fraction
    upper: Fraction
    lower_pair: tuple[int, int] | None
    upper_pair: tuple[int, int]
    lower_intercept: Fraction | None
    upper_intercept: Fraction | None


@dataclass(frozen=True)
class OrderCertificate:
    """Depth-ordered chain indices and a finite interval hitting set."""

    chain: tuple[int, ...]
    hitting_ticks: tuple[int, ...]
    optimality_proved: bool


def _source_identifier(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value.strip() == value


def _ordered(bands: tuple[Band, ...]) -> tuple[Band, ...]:
    if any(
        not _source_identifier(item.sample_id)
        or not _source_identifier(item.claim_id)
        or not isinstance(item.depth, Fraction)
        for item in bands
    ):
        raise ValueError("source identities and exact rational depths are required")
    ordered = tuple(sorted(bands, key=lambda item: item.depth))
    if (
        len(ordered) < 2
        or len({item.sample_id for item in ordered}) != len(ordered)
        or len({item.claim_id for item in ordered}) != len(ordered)
    ):
        raise ValueError(
            "at least two distinct sample and claim identities are required"
        )
    if len({item.depth for item in ordered}) != len(ordered):
        raise ValueError("tied sample depths require source reconciliation")
    if any(
        type(item.lower) is not int
        or type(item.upper) is not int
        or item.lower > item.upper
        for item in ordered
    ):
        raise ValueError("closed integer age bands are required")
    return ordered


def gap_certificate(bands: tuple[Band, ...]) -> GapCertificate:
    """Maximize common nonnegative integer gap on the comparable subsequence."""
    rows = _ordered(bands)
    limit, i, j = min(
        ((rows[j].upper - rows[i].lower) // (j - i), i, j)
        for i, j in combinations(range(len(rows)), 2)
    )
    if limit < 0:
        raise ValueError("no nondecreasing assignment exists")
    schedule = [rows[0].lower]
    for row in rows[1:]:
        schedule.append(max(row.lower, schedule[-1] + limit))
    if any(value > row.upper for value, row in zip(schedule, rows, strict=True)):
        raise ValueError("gap certificate is inconsistent")
    return GapCertificate(limit, tuple(schedule), (i, j))


def check_gap_certificate(
    bands: tuple[Band, ...], certificate: GapCertificate, checker: Path
) -> bool:
    """Check a finite integer certificate with the governed Lean executable.

    The executable proves the represented band/gap result, not source dating
    validity or the independence of the original uncertainty bands.
    """
    rows = _ordered(bands)
    i, j = certificate.next_gap_violation
    request = {
        "bands": [{"lower": row.lower, "upper": row.upper} for row in rows],
        "ages": list(certificate.schedule),
        "gap": certificate.gap,
        "i": i,
        "j": j,
    }
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    if (result.returncode, result.stdout) == (0, b"accepted\n"):
        return True
    if (result.returncode, result.stdout) == (1, b"rejected\n"):
        return False
    raise ValueError("governed depth-gap checker failed")


def slope_certificate(bands: tuple[Band, ...]) -> SlopeCertificate:
    """Intersect exact pairwise slope bounds and provide endpoint intercepts."""
    rows = _ordered(bands)
    lower = Fraction(0)
    lower_pair = None
    upper: Fraction | None = None
    upper_pair = (0, 1)
    for i, j in combinations(range(len(rows)), 2):
        a, b = rows[i], rows[j]
        delta = b.depth - a.depth
        lo, hi = (
            Fraction(b.lower - a.upper) / delta,
            Fraction(b.upper - a.lower) / delta,
        )
        if lo > lower:
            lower, lower_pair = lo, (i, j)
        if upper is None or hi < upper:
            upper, upper_pair = hi, (i, j)
    assert upper is not None
    if lower > upper:
        return SlopeCertificate(lower, upper, lower_pair, upper_pair, None, None)

    def intercept(slope: Fraction) -> Fraction:
        value = max(Fraction(row.lower) - slope * row.depth for row in rows)
        if any(value + slope * row.depth > row.upper for row in rows):
            raise ValueError("slope certificate is inconsistent")
        return value

    return SlopeCertificate(
        lower, upper, lower_pair, upper_pair, intercept(lower), intercept(upper)
    )


def check_affine_witness(
    bands: tuple[Band, ...], slope: Fraction, intercept: Fraction, checker: Path
) -> bool:
    """Check exact rational source depths, a slope and an intercept in Lean."""
    rows = _ordered(bands)
    if not isinstance(slope, Fraction) or not isinstance(intercept, Fraction):
        raise ValueError("exact rational slope and intercept are required")
    offsets = [slope * row.depth for row in rows]
    scale = math.lcm(intercept.denominator, *(value.denominator for value in offsets))
    request = {
        "bands": [
            {
                "lower": row.lower,
                "upper": row.upper,
                "depthNum": row.depth.numerator,
                "depthDen": row.depth.denominator,
            }
            for row in rows
        ],
        "offsets": [int(value * scale) for value in offsets],
        "scale": scale,
        "slopeNum": slope.numerator,
        "slopeDen": slope.denominator,
        "intercept": int(intercept * scale),
    }
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    if (result.returncode, result.stdout) == (0, b"accepted\n"):
        return True
    if (result.returncode, result.stdout) == (1, b"rejected\n"):
        return False
    raise ValueError("governed depth-affine checker failed")


def check_slope_conflict(
    bands: tuple[Band, ...], certificate: SlopeCertificate, checker: Path
) -> bool:
    """Certify incompatible pair bounds, conditional on exact source encoding.

    A conflict caused only by the nonnegative-slope boundary has no pairwise
    lower witness here and is conservatively returned as inconclusive.
    """
    rows = _ordered(bands)
    if certificate.lower_pair is None:
        return False
    depth_scale = math.lcm(*(row.depth.denominator for row in rows))
    i, j = certificate.lower_pair
    k, upper_right = certificate.upper_pair
    request = {
        "bands": [
            {
                "lower": row.lower,
                "upper": row.upper,
                "depth": int(row.depth * depth_scale),
                "depthNum": row.depth.numerator,
                "depthDen": row.depth.denominator,
            }
            for row in rows
        ],
        "depthScale": depth_scale,
        "i": i,
        "j": j,
        "k": k,
        "l": upper_right,
    }
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    if (result.returncode, result.stdout) == (0, b"accepted\n"):
        return True
    if (result.returncode, result.stdout) == (1, b"rejected\n"):
        return False
    raise ValueError("governed depth-conflict checker failed")


def order_certificate(bands: tuple[Band, ...]) -> OrderCertificate:
    """Return a maximal depth-ordered separated chain and an interval hitting set."""
    rows = _ordered(bands)
    paths: list[tuple[int, ...]] = []
    for j, row in enumerate(rows):
        previous = [paths[i] for i in range(j) if rows[i].upper < row.lower]
        paths.append(max(previous, key=len, default=()) + (j,))
    chain = max(paths, key=len)
    ticks: list[int] = []
    for row in sorted(rows, key=lambda item: item.upper):
        if not ticks or not row.lower <= ticks[-1] <= row.upper:
            ticks.append(row.upper)
    if any(not any(row.lower <= tick <= row.upper for tick in ticks) for row in rows):
        raise ValueError("hitting certificate is inconsistent")
    return OrderCertificate(chain, tuple(ticks), len(chain) == len(ticks))


def check_order_certificate(
    bands: tuple[Band, ...], certificate: OrderCertificate, checker: Path
) -> bool:
    """Check a represented strict chain and matching hitting upper bound."""
    rows = _ordered(bands)
    request = {
        "bands": [{"lower": row.lower, "upper": row.upper} for row in rows],
        "indices": list(certificate.chain),
        "ticks": list(certificate.hitting_ticks),
    }
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    if (result.returncode, result.stdout) == (0, b"accepted\n"):
        return True
    if (result.returncode, result.stdout) == (1, b"rejected\n"):
        return False
    raise ValueError("governed depth-order checker failed")


def retained_alternative_evidence(
    raw: bytes, expected_sha256: str, site_id: str
) -> RetainedAlternative:
    """Read a source-bound panel with its collection and chronology owners."""
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("source readiness report digest differs")
    report = json.loads(raw, parse_float=Decimal)
    if report.get("schema_version") != "neotoma-source-first-observed-readiness.v1":
        raise ValueError("source readiness profile differs")
    sites = [site for site in report["sites"] if site["site_id"] == site_id]
    if len(sites) != 1:
        raise ValueError("source site identity is missing or ambiguous")
    site = sites[0]
    units = tuple(
        sample.get("collection_unit_id") for sample in site["sample_universe"]
    )
    if any(not _source_identifier(unit) for unit in units) or len(set(units)) != 1:
        raise ValueError("alternative chronology needs one identified collection unit")
    collection_unit_id = units[0]
    sample_ids = tuple(sample.get("sample_id") for sample in site["sample_universe"])
    if any(not _source_identifier(sample_id) for sample_id in sample_ids):
        raise ValueError("source sample identities are invalid")
    depths = {
        sample["sample_id"]: sample["source_depth"]
        for sample in site["sample_universe"]
    }
    if len(depths) != len(site["sample_universe"]):
        raise ValueError("source sample identities are duplicated")
    claims = [
        entry
        for entry in site["chronology_claim_ledger"]
        if entry.get("claim") and entry["claim"].get("is_default_chronology") is False
    ]
    if any(not _source_identifier(entry.get("sample_id")) for entry in claims):
        raise ValueError("alternative chronology sample identities are invalid")
    if len(claims) != len(depths) or {entry["sample_id"] for entry in claims} != set(
        depths
    ):
        raise ValueError("alternative chronology does not cover the source samples")
    chronology_ids = tuple(entry["claim"].get("chronology_id") for entry in claims)
    if (
        len({entry["sample_id"] for entry in claims}) != len(claims)
        or any(not _source_identifier(value) for value in chronology_ids)
        or len(set(chronology_ids)) != 1
    ):
        raise ValueError("alternative chronology identity is missing or ambiguous")
    chronology_id = chronology_ids[0]
    bands, refused = [], []
    age_types: set[str] = set()
    age_units: set[str] = set()
    for entry in claims:
        claim, sample = entry["claim"], entry["sample_id"]
        if claim["comparability_status"] != "comparable":
            refused.append(sample)
            continue
        if entry["status"] != "selected" or entry["selected_claim_ids"] != [
            claim["chronology_claim_id"]
        ]:
            raise ValueError("comparable claim identity is unresolved")
        for key, values in (
            ("source_age_type", age_types),
            ("source_age_unit", age_units),
        ):
            value = claim.get(key)
            if not isinstance(value, str) or not value or value.strip() != value:
                raise ValueError("comparable source age metadata is invalid")
            values.add(value)
        depth = depths[sample]
        if isinstance(depth, bool) or not isinstance(depth, (int, Decimal)):
            raise ValueError(
                "source depth is unavailable or not an exact printed number"
            )
        bands.append(
            Band(
                sample,
                claim["chronology_claim_id"],
                Fraction(depth),
                claim["younger_bp"],
                claim["older_bp"],
            )
        )
    return RetainedAlternative(
        _ordered(tuple(bands)),
        tuple(sorted(refused)),
        collection_unit_id,
        chronology_id,
        tuple(sorted(age_types)),
        tuple(sorted(age_units)),
    )


def retained_alternative(
    raw: bytes, expected_sha256: str, site_id: str
) -> tuple[tuple[Band, ...], tuple[str, ...]]:
    """Read one source-bound panel; return refused sample IDs separately."""
    evidence = retained_alternative_evidence(raw, expected_sha256, site_id)
    return evidence.bands, evidence.refused_sample_ids
