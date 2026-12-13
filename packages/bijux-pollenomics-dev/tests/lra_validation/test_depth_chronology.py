"""Certificates over retained comparable source bands and adverse controls."""

from dataclasses import replace
from fractions import Fraction
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.lra_validation.depth_chronology import (
    Band,
    OrderCertificate,
    check_affine_witness,
    check_gap_certificate,
    check_order_certificate,
    check_slope_conflict,
    gap_certificate,
    order_certificate,
    retained_alternative,
    slope_certificate,
)

REPORT_SHA = "9d399326f4c9a476df31a062a7f97aeb9f97570dbbf0477449e29d840c75cb45"
ROOT = Path(__file__).resolve().parents[4]


@pytest.fixture(scope="module")
def source() -> bytes:
    path = Path(
        os.environ.get(
            "BIJUX_DEPTH_CHRONOLOGY_REPORT",
            ROOT / "docs/report/propagation/source-first-observed/report.json",
        )
    )
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == REPORT_SHA
    return raw


def _check_gap(
    bands: tuple[Band, ...], expected: int, witness: tuple[int, int]
) -> None:
    result = gap_certificate(bands)
    assert (result.gap, result.next_gap_violation) == (expected, witness)
    assert all(
        row.lower <= age <= row.upper
        for row, age in zip(bands, result.schedule, strict=True)
    )
    assert all(
        right - left >= expected for left, right in itertools.pairwise(result.schedule)
    )
    i, j = witness
    assert bands[i].lower + (j - i) * (expected + 1) > bands[j].upper


@pytest.mark.parametrize(
    "site,count,refused,gap,witness,adjacent",
    [("12", 131, 4, 68, (0, 29), 416), ("3009", 28, 0, 247, (4, 19), 532)],
)
def test_full_retained_comparable_panel(
    source: bytes,
    site: str,
    count: int,
    refused: int,
    gap: int,
    witness: tuple[int, int],
    adjacent: int,
) -> None:
    bands, excluded = retained_alternative(source, REPORT_SHA, f"neotoma:site:{site}")
    assert (len(bands), len(excluded)) == (count, refused)
    assert (
        min(right.upper - left.lower for left, right in itertools.pairwise(bands))
        == adjacent
    )
    _check_gap(bands, gap, witness)
    if site == "12":
        assert bands[0].lower == 9 and bands[29].upper == 2009 and 9 + 29 * 69 > 2009
    else:
        assert bands[4].lower + 15 * 248 > bands[19].upper


def test_retained_exact_affine_feasibility_and_endpoint_witnesses(
    source: bytes,
) -> None:
    first, _ = retained_alternative(source, REPORT_SHA, "neotoma:site:12")
    second, _ = retained_alternative(source, REPORT_SHA, "neotoma:site:3009")
    failure = slope_certificate(first)
    assert (failure.lower, failure.upper, failure.lower_pair, failure.upper_pair) == (
        Fraction(923, 35),
        Fraction(400, 29),
        (31, 38),
        (0, 29),
    )
    assert failure.lower_intercept is failure.upper_intercept is None
    accepted = slope_certificate(second)
    assert (accepted.lower, accepted.upper) == (Fraction(299, 56), Fraction(1948, 245))
    for slope, intercept in (
        (accepted.lower, accepted.lower_intercept),
        (accepted.upper, accepted.upper_intercept),
    ):
        assert intercept is not None
        assert all(
            row.lower <= intercept + slope * row.depth <= row.upper for row in second
        )
    assert slope_certificate(tuple(reversed(second))) == accepted


@pytest.mark.parametrize("site,expected", [("12", 15), ("3009", 6)])
def test_retained_order_chain_has_matching_hitting_upper_bound(
    source: bytes, site: str, expected: int
) -> None:
    rows, _ = retained_alternative(source, REPORT_SHA, f"neotoma:site:{site}")
    result = order_certificate(rows)
    assert (
        result.optimality_proved
        and len(result.chain) == len(result.hitting_ticks) == expected
    )
    assert all(
        rows[i].upper < rows[j].lower for i, j in itertools.pairwise(result.chain)
    )
    assert all(
        any(row.lower <= tick <= row.upper for tick in result.hitting_ticks)
        for row in rows
    )


def _band(i: int, low: int, high: int) -> Band:
    return Band(str(i), f"claim:{i}", Fraction(i), low, high)


def test_touching_and_reversed_disjoint_bands_never_claim_strict_chain() -> None:
    touching = (_band(0, 0, 3), _band(1, 3, 7))
    assert order_certificate(touching).chain == (0,)
    reversed_bands = (_band(0, 5, 6), _band(1, 0, 1))
    result = order_certificate(reversed_bands)
    assert len(result.chain) == 1 and not result.optimality_proved
    with pytest.raises(ValueError, match="no nondecreasing"):
        gap_certificate(reversed_bands)


def test_tied_depth_and_changed_source_are_refused(source: bytes) -> None:
    with pytest.raises(ValueError, match="tied sample depths"):
        slope_certificate((_band(0, 0, 1), Band("other", "other", Fraction(0), 2, 3)))
    with pytest.raises(ValueError, match="digest differs"):
        retained_alternative(source + b" ", REPORT_SHA, "neotoma:site:12")


def test_claim_identity_and_exact_depth_are_required() -> None:
    with pytest.raises(ValueError, match="distinct sample and claim"):
        gap_certificate((_band(0, 0, 1), Band("other", "claim:0", Fraction(1), 1, 2)))
    with pytest.raises(ValueError, match="exact rational depths"):
        gap_certificate((_band(0, 0, 1), Band("other", "claim:1", 1.5, 1, 2)))  # type: ignore[arg-type]


def test_retained_panel_matches_current_pinned_native_rows(source: bytes) -> None:
    root = Path(
        os.environ.get(
            "BIJUX_DEPTH_CHRONOLOGY_NATIVE", ROOT / "data/neotoma/relational"
        )
    )
    report = json.loads(source)
    manifest_path = root / "manifest.json"
    sample_path = root / "surfaces/samples/part-00001.json"
    age_path = root / "surfaces/age_claims/part-00001.json"
    manifest, samples, ages = (
        path.read_bytes() for path in (manifest_path, sample_path, age_path)
    )
    assert (
        hashlib.sha256(manifest).hexdigest()
        == report["source_identity"]["manifest_sha256"]
    )
    surfaces = {
        x["surface"]: x for x in report["source_identity"]["verified_native_surfaces"]
    }
    assert (
        hashlib.sha256(samples).hexdigest()
        == surfaces["samples"]["verified_parts"][0]["sha256"]
    )
    assert (
        hashlib.sha256(ages).hexdigest()
        == surfaces["age_claims"]["verified_parts"][0]["sha256"]
    )
    native_samples = {row["sample_id"]: row for row in json.loads(samples)["rows"]}
    native_ages = {row["chronology_claim_id"]: row for row in json.loads(ages)["rows"]}
    for site in report["sites"]:
        for sample in site["sample_universe"]:
            native = native_samples[sample["sample_id"]]
            assert native["site_id"] == site["site_id"]
            assert native["source_depth"] == sample["source_depth"]
            assert native["collection_unit_id"] == sample["collection_unit_id"]
        for entry in site["chronology_claim_ledger"]:
            claim = entry["claim"]
            assert claim is not None
            native = native_ages[claim["chronology_claim_id"]]
            assert native["source_record_id"] == entry["sample_id"]
            for field, value in claim.items():
                assert native[field] == value


def test_small_integer_gap_matches_exhaustive_schedules() -> None:
    intervals = [(low, high) for low in range(3) for high in range(low, 3)]
    for triple in itertools.product(intervals, repeat=3):
        bands = tuple(_band(i, low, high) for i, (low, high) in enumerate(triple))
        schedules = list(
            itertools.product(*(range(row.lower, row.upper + 1) for row in bands))
        )
        feasible = [
            min(b - a for a, b in itertools.pairwise(ages))
            for ages in schedules
            if all(a <= b for a, b in itertools.pairwise(ages))
        ]
        if not feasible:
            with pytest.raises(ValueError, match="no nondecreasing"):
                gap_certificate(bands)
        else:
            assert gap_certificate(bands).gap == max(feasible)


def test_compiled_depth_gap_certificate_checks_real_consumer(source: bytes) -> None:
    selected = os.environ.get("BIJUX_LRA_DEPTH_GAP_CHECKER")
    if selected is None:
        pytest.skip("Compiled depth-gap checker was not selected")
    checker = Path(selected)
    for site in ("12", "3009"):
        bands, _ = retained_alternative(source, REPORT_SHA, f"neotoma:site:{site}")
        result = gap_certificate(bands)
        assert check_gap_certificate(bands, result, checker)
        assert not check_gap_certificate(
            bands, replace(result, gap=result.gap + 1), checker
        )
        bad_schedule = list(result.schedule)
        bad_schedule[0] = bands[0].lower - 1
        assert not check_gap_certificate(
            bands, replace(result, schedule=tuple(bad_schedule)), checker
        )
        assert not check_gap_certificate(
            bands, replace(result, next_gap_violation=(0, 1)), checker
        )


def test_compiled_affine_endpoint_witnesses_use_exact_source_depths(
    source: bytes,
) -> None:
    selected = os.environ.get("BIJUX_LRA_DEPTH_AFFINE_CHECKER")
    if selected is None:
        pytest.skip("Compiled depth-affine checker was not selected")
    checker = Path(selected)
    rows, _ = retained_alternative(source, REPORT_SHA, "neotoma:site:3009")
    result = slope_certificate(rows)
    for slope, intercept in (
        (result.lower, result.lower_intercept),
        (result.upper, result.upper_intercept),
    ):
        assert intercept is not None
        assert check_affine_witness(rows, slope, intercept, checker)
        assert not check_affine_witness(rows, slope, intercept + 1, checker)
    first, _ = retained_alternative(source, REPORT_SHA, "neotoma:site:12")
    impossible = slope_certificate(first)
    candidate = max(Fraction(row.lower) - impossible.lower * row.depth for row in first)
    assert not check_affine_witness(first, impossible.lower, candidate, checker)
    request = {
        "bands": [
            {"lower": 0, "upper": 0, "depthNum": 0, "depthDen": 1},
            {"lower": 1, "upper": 1, "depthNum": 1, "depthDen": 1},
        ],
        "offsets": [0, 1],
        "scale": 1,
        "slopeNum": 1,
        "slopeDen": 1,
        "intercept": 0,
    }

    def check(payload: dict[str, Any]) -> bool:
        output = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )
        assert (output.returncode, output.stdout) in {
            (0, b"accepted\n"),
            (1, b"rejected\n"),
        }
        return output.returncode == 0

    assert check(request)
    request["offsets"] = [0, 0]
    assert not check(request)


def test_compiled_depth_order_certifies_real_chains_and_rejects_touching(
    source: bytes,
) -> None:
    selected = os.environ.get("BIJUX_LRA_DEPTH_ORDER_CHECKER")
    if selected is None:
        pytest.skip("Compiled depth-order checker was not selected")
    checker = Path(selected)
    for site, expected in (("12", 15), ("3009", 6)):
        bands, _ = retained_alternative(source, REPORT_SHA, f"neotoma:site:{site}")
        result = order_certificate(bands)
        assert len(result.chain) == len(result.hitting_ticks) == expected
        assert check_order_certificate(bands, result, checker)
        i, j = result.chain[:2]
        touching = list(bands)
        touching[j] = replace(touching[j], lower=bands[i].upper)
        assert not check_order_certificate(tuple(touching), result, checker)
    reversed_bands = (_band(0, 5, 6), _band(1, 0, 1))
    reversed_chain = OrderCertificate((0, 1), (0, 5), True)
    assert not check_order_certificate(reversed_bands, reversed_chain, checker)


def test_compiled_affine_conflict_rejects_every_scaled_rational_slope(
    source: bytes,
) -> None:
    selected = os.environ.get("BIJUX_LRA_DEPTH_CONFLICT_CHECKER")
    if selected is None:
        pytest.skip("Compiled depth-conflict checker was not selected")
    checker = Path(selected)
    first, _ = retained_alternative(source, REPORT_SHA, "neotoma:site:12")
    certificate = slope_certificate(first)
    assert certificate.lower_pair == (31, 38)
    assert certificate.upper_pair == (0, 29)
    assert check_slope_conflict(first, certificate, checker)
    assert not check_slope_conflict(
        first, replace(certificate, upper_pair=(31, 38)), checker
    )
    second, _ = retained_alternative(source, REPORT_SHA, "neotoma:site:3009")
    assert not check_slope_conflict(second, slope_certificate(second), checker)
