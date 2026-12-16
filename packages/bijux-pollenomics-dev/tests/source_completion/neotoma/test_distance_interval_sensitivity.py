"""Check conditional nearest-distance scenarios and their formal protocol."""

from copy import deepcopy
from decimal import Decimal
from itertools import product
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma import (
    landclim_distance_sensitivity as bridge,
)

ROOT = Path(__file__).resolve().parents[5]


def checker(path: str | None) -> Path:
    if not path:
        pytest.skip("Compiled distance-intervals checker was not selected")
    return Path(path)


def run(
    binary: Path, claims: list[dict[str, Any]]
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(binary)],
        input=json.dumps(claims).encode(),
        capture_output=True,
        timeout=120,
        check=False,
    )


def test_outward_encoding_contains_the_exact_float() -> None:
    for value in (0.0, 0.1, 1.2345678901234567, 20000.0):
        lower, upper = bridge.enclose_km(value, 1_000_000)
        numerator, denominator = value.as_integer_ratio()
        scaled = numerator * bridge.TICKS_PER_KM
        assert lower * denominator <= scaled <= upper * denominator
        assert upper - lower <= 2_000_001
    for value in (-1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="invalid"):
            bridge.enclose_km(value, 0)
    with pytest.raises(ValueError, match="invalid"):
        bridge.enclose_km(1.0, -1)
    assert bridge._point({"longitude": 12900000000000000, "latitude": -1}) == (
        float(Decimal("12.9")),
        float(Decimal("-0.000000000000001")),
    )


def test_distance_intervals_protocol() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_DISTANCE_INTERVALS_CHECKER"))
    tied: dict[str, Any] = {
        "intervals": [
            {"identity": "a", "lower": 0, "upper": 2},
            {"identity": "b", "lower": 2, "upper": 4},
        ],
        "possible": ["a", "b"],
        "necessary": [],
    }
    assert (run(binary, [tied]).returncode, run(binary, [tied]).stdout) == (
        0,
        b"distance-intervals-accepted\n",
    )
    reversed_claim = deepcopy(tied)
    reversed_claim["intervals"].reverse()
    reversed_claim["possible"].reverse()
    assert run(binary, [reversed_claim]).returncode == 0
    for changed in (
        {**tied, "possible": ["a"]},
        {**tied, "necessary": ["a"]},
        {**tied, "possible": ["a", "b", "absent"]},
        {**tied, "intervals": [tied["intervals"][0]] * 2},
        {**tied, "intervals": [{"identity": "a", "lower": -1, "upper": 2}]},
        {**tied, "intervals": [{"identity": "a", "lower": 2, "upper": 1}]},
    ):
        assert run(binary, [changed]).returncode != 0
    assert run(binary, []).returncode != 0
    intervals = [(lo, hi) for lo in range(4) for hi in range(lo, 4)]
    exhaustive: list[dict[str, Any]] = []
    for (lo, hi), (rlo, rhi) in product(intervals, repeat=2):
        choices = [(x, y) for x in range(lo, hi + 1) for y in range(rlo, rhi + 1)]
        exhaustive.append(
            {
                "intervals": [
                    {"identity": "a", "lower": lo, "upper": hi},
                    {"identity": "b", "lower": rlo, "upper": rhi},
                ],
                "possible": [
                    identity
                    for identity, predicate in (
                        ("a", any(x <= y for x, y in choices)),
                        ("b", any(y <= x for x, y in choices)),
                    )
                    if predicate
                ],
                "necessary": [
                    identity
                    for identity, predicate in (
                        ("a", all(x < y for x, y in choices)),
                        ("b", all(y < x for x, y in choices)),
                    )
                    if predicate
                ],
            }
        )
    assert run(binary, exhaustive).returncode == 0
    altered = deepcopy(exhaustive)
    altered[0]["possible"].pop()
    assert run(binary, altered).returncode != 0


def test_checked_source_sensitivity() -> None:
    result = bridge.checked_result(
        ROOT, checker(os.environ.get("BIJUX_LRA_DISTANCE_INTERVALS_CHECKER"))
    )
    subjects = result["subjects"]
    assert len(subjects) == 77
    assert sum(row["scenarios"] is None for row in subjects) == 9
    evaluated = [row for row in subjects if row["scenarios"] is not None]
    assert [
        sum(len(row["scenarios"][scenario]["possible"]) > 1 for row in evaluated)
        for scenario in bridge.SCENARIOS
    ] == [6, 6, 10]
    site = next(row for row in subjects if row["site_id"] == "neotoma:site:28857")
    assert site["scenarios"]["one_metre"]["possible"] == ["HOLK", "KALV", "TRAL"]
    assert not site["scenarios"]["one_metre"]["necessary"]
    assert "not estimates of coordinate error" in result["scope"]


@pytest.mark.parametrize(
    "code,output", [(1, b"distance-intervals-accepted\n"), (0, b"wrong\n")]
)
def test_failed_checker_cannot_publish(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, code: int, output: bytes
) -> None:
    monkeypatch.setattr(bridge, "prepare", lambda _root: ([{}], []))
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, code, output, b""),
    )
    with pytest.raises(ValueError, match="checker refused"):
        bridge.checked_result(tmp_path, tmp_path / "checker")


def test_point_decoding_matches_pinned_workbook_float_projection() -> None:
    from bijux_pollenomics_dev.source_completion import swedish_site_identity
    from bijux_pollenomics_dev.source_completion.neotoma import (
        landclim_point_coincidence,
    )

    claims, outcomes = landclim_point_coincidence.prepare(ROOT)
    sites = swedish_site_identity.published_sites(
        ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        ROOT / "data/landclim/raw/landclim_sources.json",
    )
    expected = {site["sequence"]: site["point"] for site in sites}
    for record in claims[0]["records"]:
        assert bridge._point(record["point"]) == expected[record["identity"]]
    capture = json.loads(
        (ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json").read_text()
    )
    sources = {row["site_id"]: row["source_payload"] for row in capture["rows"]}
    evaluated = [row for row in outcomes if row["status"] == "evaluated"]
    for claim, subject in zip(claims, evaluated, strict=True):
        assert bridge._point(claim["target"]) == swedish_site_identity.point_geometry(
            sources[subject["site_id"]]
        )
