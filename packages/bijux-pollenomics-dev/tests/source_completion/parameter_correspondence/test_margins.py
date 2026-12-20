"""Source-bound rational parameter correspondence and margin controls."""

from __future__ import annotations

from decimal import localcontext
from fractions import Fraction as F
from pathlib import Path
import shutil

import pytest

from bijux_pollenomics_dev.source_completion.landclim_parameter_correspondence import (
    AUTHOR,
    PUBLISHED,
    publish,
)
from bijux_pollenomics_dev.source_completion.parameter_correspondence.margins import (
    RETAINED,
    SOURCE_SHA256,
    PublishedParameter,
    assess,
    pair_candidates,
    sd_comparison,
)

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "configs").is_dir())


def test_exact_sd_boundaries_and_irrational_enclosure() -> None:
    """Compare squares and bound roots without treating rounding as equality."""
    value, tolerance = F(2), F(1, 10)
    assert sd_comparison((value - tolerance) ** 2, value, tolerance)["within_tolerance"]
    assert sd_comparison((value + tolerance) ** 2, value, tolerance)["within_tolerance"]
    assert not sd_comparison((value + tolerance) ** 2 + F(1, 10**12), value, tolerance)[
        "within_tolerance"
    ]
    assert sd_comparison(F(0), F(1, 10), F(1, 5))["within_tolerance"]
    exact = sd_comparison(F(4), F(2), F(0))
    assert exact["within_tolerance"] and exact["sqrt_exactly_equals_displayed"]
    irrational = sd_comparison(F(2), F(7, 5), F(1, 10))
    lo, hi = map(F, irrational["sqrt_enclosure"])
    assert lo * lo < 2 < hi * hi
    assert not irrational["sqrt_exactly_equals_displayed"]
    with pytest.raises(ValueError):
        sd_comparison(F(-1), F(1), F(1))


def test_pair_threshold_ties_and_excluded_competitors() -> None:
    """Preserve exact boundary equality and every tied competitor identity."""
    paper = [
        PublishedParameter("boundary", F(11, 10), F(1), F(1)),
        PublishedParameter("outside-a", F(6, 5), F(1), F(1)),
        PublishedParameter("outside-b", F(4, 5), F(1), F(1)),
        PublishedParameter("wrong-fsp", F(1), F(1), F(2)),
    ]
    result = pair_candidates(F(1), F(1), paper, F(1, 10))
    assert result["within_names"] == ["boundary"]
    assert result["within_margins"] == {"boundary": "0"}
    assert result["nearest_excluded_names"] == ["outside-a", "outside-b"]
    assert result["nearest_excluded_margin"] == "1/10"
    wider = pair_candidates(F(1), F(1), paper, F(1, 5))
    assert wider["within_names"] == ["boundary", "outside-a", "outside-b"]
    assert wider["different_fsp_excluded_count"] == 1
    with pytest.raises(ValueError, match="not unique"):
        pair_candidates(F(1), F(1), paper + [paper[0]], F(1, 10))


def test_retained_account_and_actual_publisher(tmp_path: Path) -> None:
    """Bind all 31 exact decisions to retained bytes and real publisher output."""
    result = assess(ROOT)
    assert len(result["rows"]) == 31
    assert result["matching_status"] == "unique_one_to_one"
    assert sum(row["sd"]["within_tolerance"] for row in result["rows"]) == 28
    assert all(len(row["alpha_pairing"]["within_names"]) == 1 for row in result["rows"])
    with localcontext() as ctx:
        ctx.prec = 4
        assert assess(ROOT) == result
    publish(ROOT, tmp_path / "publisher")
    assert (tmp_path / "publisher/report.json").read_bytes() == (
        ROOT / RETAINED
    ).read_bytes()


def test_changed_source_and_tolerance(tmp_path: Path) -> None:
    """Changed retained bytes refuse and a changed tolerance remains hypothetical."""
    for relative in (AUTHOR, PUBLISHED, RETAINED):
        output = tmp_path / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, output)
    assert len(SOURCE_SHA256) == 3
    for relative in (AUTHOR, PUBLISHED, RETAINED):
        path = tmp_path / relative
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        with pytest.raises(ValueError, match="identity differs"):
            assess(tmp_path)
        path.write_bytes(original)
    changed = assess(ROOT, tolerance=F(0))
    assert changed["tolerance"] == "0"
    assert changed["matching_status"] == "ambiguous_or_incomplete"
    assert any(not row["alpha_pairing"]["within_names"] for row in changed["rows"])


def test_source_bound_cli_and_changed_value() -> None:
    """The on-demand account keeps represented values and rejects bad tolerance."""
    import json
    import subprocess
    import sys

    command = [
        sys.executable,
        "-m",
        "bijux_pollenomics_dev.source_completion.parameter_correspondence",
        "--repository",
        str(ROOT),
    ]
    accepted = subprocess.run(
        command, cwd=ROOT, check=True, capture_output=True, text=True
    )
    assert json.loads(accepted.stdout)["matching_status"] == "unique_one_to_one"
    refused = subprocess.run(
        command + ["--tolerance", "nan"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert refused.returncode != 0 and refused.stdout == ""
    paper = [PublishedParameter("x", F(1), F(0), F(1))]
    assert pair_candidates(F(1), F(1), paper, F(1, 10))["within_names"] == ["x"]
    assert pair_candidates(F(6, 5), F(1), paper, F(1, 10))["within_names"] == []


def test_all_retained_pairing_margins_against_literal_oracle() -> None:
    """Recompute every exact alpha candidate independently from source strings."""
    import json

    authors = json.loads((ROOT / AUTHOR).read_bytes())["parameters"]
    paper = json.loads((ROOT / PUBLISHED).read_bytes())["rows"]
    result = assess(ROOT)
    published = [
        (
            row["parameter_source_name"],
            F(row["parameter_ppe_source_text"].split(" (", 1)[0]),
            F(row["parameter_fsp_source_text"].rstrip("*")),
        )
        for row in paper
    ]
    tolerance = F(50001, 100000000)
    for author, observed in zip(authors, result["rows"], strict=True):
        alpha, fsp = F(author["alpha_source_text"]), F(author["fall_speed_source_text"])
        distances = [
            (name, abs(alpha - ppe)) for name, ppe, speed in published if speed == fsp
        ]
        included = {
            name: str(tolerance - distance)
            for name, distance in distances
            if distance <= tolerance
        }
        outside = [
            (name, distance) for name, distance in distances if distance > tolerance
        ]
        assert observed["alpha_pairing"]["within_margins"] == included
        if outside:
            minimum = min(distance for _, distance in outside)
            assert observed["alpha_pairing"]["nearest_excluded_margin"] == str(
                minimum - tolerance
            )
            assert observed["alpha_pairing"]["nearest_excluded_names"] == [
                name for name, distance in outside if distance == minimum
            ]
        else:
            assert observed["alpha_pairing"]["nearest_excluded_margin"] is None
