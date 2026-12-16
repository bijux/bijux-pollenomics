"""Exact complementary anchor-share extrema and their governed checker."""

from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations, product
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    anchor_share_certificate as bridge,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    closed_cover,
)

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
SOURCE = (
    ROOT
    / "reports/science/pollen-reconstruction/spatial-field-forward/continuous-receiver/receiver-angle-moments-result.json"
)
SHA = "79aabe3fb9f63d0bfeaf899fa65682be32ac31ab872a8989ec7f2eefaf657d4f"


def checker(value: str | None) -> Path:
    if not value:
        pytest.skip("Compiled anchor-share checker was not selected")
    return Path(value)


def run(
    binary: Path, claims: list[dict[str, int]]
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(binary)],
        input=json.dumps(claims).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )


def vertices(k: tuple[F, F], a: tuple[F, F], b: tuple[F, F]) -> set[tuple[F, F]]:
    lines = (
        [(F(1), F(0), x) for x in a]
        + [(F(0), F(1), x) for x in b]
        + [(F(1), F(1), x) for x in k]
    )
    result = set()
    for (p, q, r), (u, v, w) in combinations(lines, 2):
        det = p * v - q * u
        if not det:
            continue
        x, y = (r * v - q * w) / det, (p * w - r * u) / det
        if (
            a[0] <= x <= a[1]
            and b[0] <= y <= b[1]
            and k[0] <= x + y <= k[1]
            and x + y > 0
        ):
            result.add((x, y))
    return result


def test_sharp_extrema_agree_with_independent_vertices() -> None:
    intervals = [(F(lo), F(hi)) for lo in range(5) for hi in range(lo, 5)]
    observed = 0
    for k, a, b in product(intervals, repeat=3):
        if k[0] <= 0:
            continue
        points = vertices(k, a, b)
        bounds = {
            "K": closed_cover.Interval(*k),
            "B1": closed_cover.Interval(*a),
            "B2": closed_cover.Interval(*b),
        }
        if not points:
            with pytest.raises(ValueError):
                closed_cover.extremal_coefficients(bounds)
            continue
        lo, hi = closed_cover.extremal_coefficients(bounds)
        assert (lo.first, lo.second) in points and (hi.first, hi.second) in points
        assert lo.share == min(x / (x + y) for x, y in points)
        assert hi.share == max(x / (x + y) for x, y in points)
        assert closed_cover.first_share(bounds) == closed_cover.Interval(
            lo.share, hi.share
        )
        observed += 1
    assert observed == 1428


def test_anchor_share_protocol() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_ANCHOR_SHARE_CHECKER"))
    bounds = {
        "K": closed_cover.Interval(F(1), F(3)),
        "B1": closed_cover.Interval(F(1), F(2)),
        "B2": closed_cover.Interval(F(1), F(1)),
    }
    encoded = bridge._encode(bounds)
    assert closed_cover.first_share(bounds) == closed_cover.Interval(F(1, 2), F(2, 3))
    accepted = run(binary, [encoded])
    assert (accepted.returncode, accepted.stdout) == (0, b"anchor-share-accepted\n")
    for key in ("lowFirst", "lowSecond", "highFirst", "highSecond"):
        altered = deepcopy(encoded)
        altered[key] += 1
        assert run(binary, [altered]).returncode != 0
    assert run(binary, []).returncode != 0


def test_source_anchor_shares_are_checked() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_ANCHOR_SHARE_CHECKER"))
    raw = SOURCE.read_bytes()
    shares = bridge.checked_shares(raw, SHA, binary)
    assert shares == closed_cover.retained_shares(raw, SHA)
    for core in ("BOKE", "BUS", "SOLSOE83"):
        assert (
            closed_cover.strict_order(shares[(core, "Betula")], shares[(core, "Ulmus")])
            == -1
        )
    with pytest.raises(ValueError, match="identity"):
        bridge.checked_shares(raw + b" ", SHA, binary)


@pytest.mark.parametrize(
    "code, output", [(1, b"anchor-share-accepted\n"), (0, b"wrong\n")]
)
def test_checker_failure_cannot_publish(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, code: int, output: bytes
) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, code, output, b""),
    )
    with pytest.raises(ValueError, match="checker refused"):
        bridge.checked_shares(SOURCE.read_bytes(), SHA, tmp_path / "checker")


def test_changed_consumer_result_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        closed_cover, "first_share", lambda _: closed_cover.Interval(F(0), F(0))
    )
    with pytest.raises(ValueError, match="differs from checker input"):
        bridge.checked_shares(SOURCE.read_bytes(), SHA, tmp_path / "checker")


def test_anchor_coefficients_reject_invalid_pairs() -> None:
    for first, second in ((F(0), F(0)), (F(-1), F(2))):
        with pytest.raises(ValueError, match="positive total"):
            closed_cover.AnchorCoefficients(first, second)
    with pytest.raises(ValueError, match="exact fractions"):
        closed_cover.AnchorCoefficients(1.0, F(1))  # type: ignore[arg-type]


def test_retained_boxes_narrow_the_prior_conservative_enclosure() -> None:
    coefficients = closed_cover.retained_coefficients(SOURCE.read_bytes(), SHA)
    widths = {}
    for key, bounds in coefficients.items():
        k, first, second = bounds["K"], bounds["B1"], bounds["B2"]
        old_lower = max(first.lower / k.upper, 1 - second.upper / k.lower, F(0))
        old_upper = min(first.upper / k.lower, 1 - second.lower / k.upper, F(1))
        revised = closed_cover.first_share(bounds)
        assert old_lower < revised.lower <= revised.upper < old_upper
        widths[key] = (revised.upper - revised.lower) / (old_upper - old_lower)
    assert F("0.694") < widths[("SOLSOE83", "Betula")] < F("0.696")
    assert F("0.637") < widths[("SOLSOE83", "Ulmus")] < F("0.639")


def test_checked_reader_prints_source_bound_cases() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_ANCHOR_SHARE_CHECKER"))
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            bridge.__name__,
            "--source",
            str(SOURCE),
            "--sha256",
            SHA,
            "--checker",
            str(binary),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    payload = json.loads(result.stdout)
    assert payload["source_sha256"] == SHA
    assert len(payload["cases"]) == 6
    assert {(row["core"], row["taxon"]) for row in payload["cases"]} == {
        (core, taxon)
        for core in ("BOKE", "BUS", "SOLSOE83")
        for taxon in ("Betula", "Ulmus")
    }
    assert "rational points satisfying additional premises" in payload["scope"]


def test_retained_anchor_boxes_bound_finer_rational_completions() -> None:
    raw = SOURCE.read_bytes()
    off_grid = 0
    for bounds in closed_cover.retained_coefficients(raw, SHA).values():
        claim = bridge._encode(bounds)
        low, high = closed_cover.extremal_coefficients(bounds)
        scale = F(claim["lowFirst"], 1) / low.first if low.first else None
        if scale is None:
            scale = F(claim["lowSecond"], 1) / low.second
        assert scale.denominator == 1 and scale > 0
        # Unequal rational denominators need not lie on the host's integer grid.
        for blend in (F(1, 3), F(2, 5), F(4, 7)):
            x = scale * (blend * low.first + (1 - blend) * high.first)
            y = scale * (blend * low.second + (1 - blend) * high.second)
            off_grid += int(x.denominator > 1 or y.denominator > 1)
            assert claim["firstLower"] <= x <= claim["firstUpper"]
            assert claim["secondLower"] <= y <= claim["secondUpper"]
            assert claim["totalLower"] <= x + y <= claim["totalUpper"]
            assert claim["lowFirst"] * (x + y) <= x * (
                claim["lowFirst"] + claim["lowSecond"]
            )
            assert x * (claim["highFirst"] + claim["highSecond"]) <= claim[
                "highFirst"
            ] * (x + y)
    assert off_grid > 0


def test_retained_box_distinct_denominator_point_has_positive_totals() -> None:
    bounds = closed_cover.retained_coefficients(SOURCE.read_bytes(), SHA)[
        ("BOKE", "Betula")
    ]
    claim = bridge._encode(bounds)
    low, high = closed_cover.extremal_coefficients(bounds)
    scale = F(claim["lowFirst"]) / low.first
    blend = F(1, 6)
    x = scale * (blend * low.first + (1 - blend) * high.first)
    y = scale * (blend * low.second + (1 - blend) * high.second)
    assert (x.denominator, y.denominator) == (3, 6)
    assert claim["lowFirst"] + claim["lowSecond"] > 0
    assert claim["highFirst"] + claim["highSecond"] > 0
    assert x + y > 0
    assert claim["firstLower"] <= x <= claim["firstUpper"]
    assert claim["secondLower"] <= y <= claim["secondUpper"]
    assert claim["totalLower"] <= x + y <= claim["totalUpper"]
    assert claim["lowFirst"] * (x + y) <= x * (claim["lowFirst"] + claim["lowSecond"])
    assert x * (claim["highFirst"] + claim["highSecond"]) <= claim["highFirst"] * (
        x + y
    )
