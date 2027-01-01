"""Exercise source-owned support and conditional one-sided screens."""

import csv
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
    Claim,
    _ticks,
    check_gap_cardinalities,
    check_interval_sets,
    checked_from_screen,
    checked_from_screens,
    diagnostics,
    from_screen,
    retained,
)


def test_interval_checker_rejects_invalid_rosters_before_execution() -> None:
    absent = Path("no-checker")
    with pytest.raises(ValueError, match="nonempty site roster"):
        check_interval_sets([], absent)
    for intervals in ([(True, 3)], [(-1, 3)], [(3, 2)], [(1.0, 3)]):
        with pytest.raises(ValueError, match="valid integer BP pairs"):
            check_interval_sets([(intervals, [])], absent)  # type: ignore[list-item]
    with pytest.raises(ValueError, match="nonempty site roster"):
        check_gap_cardinalities([], absent)
    with pytest.raises(ValueError, match="nonnegative integers"):
        check_gap_cardinalities([([], [], True, 0, 0)], absent)


def test_checked_retained_gap_cardinality() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_GAP_CHECKER")
    intervals = os.environ.get("BIJUX_LRA_SEAD_INTERVALS_CHECKER")
    if not selected or not intervals:
        pytest.skip("Compiled SEAD interval and gap checkers were not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = retained(root, interval_checker=Path(intervals), gap_checker=checker)
    assert result["eligible_claim_count"] == 13170
    assert len(result["sites"]) == 2069
    assert sum(len(item["support"]) for item in result["sites"].values()) == 11159
    assert (
        sum(
            sum(hi - lo + 1 for lo, hi in item["gaps"])
            for item in result["sites"].values()
        )
        == 37944
    )
    site = next(
        key for key, value in result["site_source_ids"].items() if value == "3840"
    )
    item = result["sites"][site]
    assert item["phases"] == [(82, 83), (105, 107)]
    assert item["gaps"] == [(84, 104)]
    check_gap_cardinalities(
        [(item["phases"], item["gaps"], 5, 21, 26), ([], [], 0, 0, 0)], checker
    )
    with pytest.raises(ValueError, match="gap checker refused"):
        check_gap_cardinalities([(item["phases"], [(85, 105)], 5, 21, 26)], checker)
    with pytest.raises(ValueError, match="gap checker refused"):
        check_gap_cardinalities([(item["phases"], item["gaps"], 6, 21, 26)], checker)
    with pytest.raises(ValueError, match="gap checker refused"):
        check_gap_cardinalities([([], [], 0, 1, 1)], checker)
    with pytest.raises(ValueError, match="gap checker refused"):
        check_gap_cardinalities([([(1, 2), (3, 4)], [], 4, 0, 4)], checker)


def test_checked_retained_interval_coalescence() -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_INTERVALS_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD interval checker was not selected")
    checker = Path(selected)
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = retained(root, interval_checker=checker)
    assert result["feature_count"] == 7244
    assert result["eligible_claim_count"] == 13170
    assert len(result["sites"]) == 2069
    site = next(
        key for key, value in result["site_source_ids"].items() if value == "3840"
    )
    assert result["sites"][site]["gaps"] == [(84, 104)]
    features = json.loads(
        (root / "data/sead/normalized/nordic_temporal_evidence.geojson").read_bytes()
    )["features"]
    retained_intervals = [
        (properties["time_start_bp"], properties["time_end_bp"])
        for feature in features
        if (properties := feature["properties"])["site_uuid"] == site
    ]
    phases = result["sites"][site]["phases"]
    check_interval_sets([(retained_intervals, phases)], checker)
    with pytest.raises(ValueError, match="checker refused"):
        check_interval_sets(
            [(retained_intervals, [(phases[0][0], phases[-1][1])])], checker
        )
    intervals = [(105, 107), (83, 83), (82, 82)]
    check_interval_sets([(intervals, [(82, 83), (105, 107)]), ([], [])], checker)
    with pytest.raises(ValueError, match="checker refused"):
        check_interval_sets([(intervals, [(82, 107)])], checker)
    with pytest.raises(ValueError, match="checker refused"):
        check_interval_sets([([(1, 1), (2, 2)], [(1, 1), (2, 2)])], checker)
    with pytest.raises(ValueError, match="checker refused"):
        check_interval_sets([(intervals, [(105, 107), (82, 83)])], checker)
    with pytest.raises(ValueError, match="checker refused"):
        check_interval_sets([(intervals, [(82, 83), (83, 83), (105, 107)])], checker)
    with pytest.raises(ValueError, match="nonempty site roster"):
        check_interval_sets([], checker)
    with pytest.raises(ValueError, match="valid integer BP pairs"):
        check_interval_sets([([(True, 3)], [(1, 3)])], checker)


def test_disjoint_support_splits_and_equal_attribution() -> None:
    result = diagnostics((Claim("a", 1, 5), Claim("b", 5, 7)))
    assert result["phases"] == [(1, 7)]
    assert result["splits"] == []
    assert result["credit"] == {"a": Fraction(9, 2), "b": Fraction(5, 2)}
    assert result["exclusive"] == {"a": 4, "b": 2}
    with pytest.raises(ValueError, match="Distinct claims"):
        diagnostics((Claim("a", 1, 1), Claim("a", 1, 1)))
    equal = diagnostics((Claim("a", 2, 2), Claim("b", 2, 2)))
    assert equal["credit"] == {"a": Fraction(1, 2), "b": Fraction(1, 2)}
    assert diagnostics(())["phases"] == diagnostics(())["gaps"] == []
    assert diagnostics((Claim("a", 82, 82), Claim("b", 83, 83), Claim("c", 105, 107)))[
        "gaps"
    ] == [(84, 104)]


def test_from_requires_exact_qualifier_and_preserves_negative_bp() -> None:
    assert from_screen([(-60, 2)], "From", 2007) == {
        "bound_bp": -57,
        "compatible": [(-60, -57)],
        "bound_supported": True,
        "other_compatible": True,
        "excluded": True,
        "context_only": True,
    }
    no_overlap = from_screen([(0, 4)], "From", 2007)
    assert no_overlap is not None and no_overlap["compatible"] == []
    assert from_screen([(0, 4)], "Unknown", 2007) is None


def test_checked_from_phase_consumer(monkeypatch: pytest.MonkeyPatch) -> None:
    selected = os.environ.get("BIJUX_LRA_SEAD_FROM_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD From checker was not selected")
    checker = Path(selected)
    for raw in (b"[]", b"{", b"{}"):
        rejected = subprocess.run(
            [str(checker)], input=raw, capture_output=True, timeout=30, check=False
        )
        assert (rejected.returncode, rejected.stdout) == (1, b"rejected\n")
    for phases, year in (
        ([(-60, 2)], 2007),
        ([(82, 83), (105, 107)], 1867),
        ([], 2007),
    ):
        assert checked_from_screen(phases, "From", year, checker) == from_screen(
            phases, "From", year
        )
    assert checked_from_screen([(1, 3)], "Unknown", 2007, checker) is None
    with pytest.raises(ValueError, match="support phases"):
        checked_from_screen([(3, 1)], "From", 2007, checker)
    from bijux_pollenomics_dev.source_completion.sead import temporal_support

    honest = from_screen([(-60, 2)], "From", 2007)
    assert honest is not None
    for key, incorrect in (
        ("compatible", [(999, 999)]),
        ("compatible", [(-60, -57.0)]),
        ("bound_supported", False),
        ("bound_supported", 1),
        ("other_compatible", False),
        ("excluded", False),
        ("bound_bp", 0),
        ("context_only", False),
    ):
        wrong = {**honest, key: incorrect}
        monkeypatch.setattr(
            temporal_support, "from_screen", lambda *_, value=wrong: value
        )
        with pytest.raises(ValueError, match="differs from checked phases"):
            checked_from_screen([(-60, 2)], "From", 2007, checker)
    monkeypatch.setattr(temporal_support, "from_screen", lambda *_: None)
    with pytest.raises(ValueError, match="qualifier admission"):
        checked_from_screen([(-60, 2)], "From", 2007, checker)
    monkeypatch.setattr(temporal_support, "from_screen", lambda *_: honest)
    with pytest.raises(ValueError, match="qualifier admission"):
        checked_from_screen([], "Unknown", 2007, checker)
    empty = from_screen([], "From", 2007)
    assert empty is not None
    monkeypatch.setattr(
        temporal_support, "from_screen", lambda *_: {**empty, "excluded": True}
    )
    with pytest.raises(ValueError, match="differs from checked phases"):
        checked_from_screen([], "From", 2007, checker)


def test_empty_from_support_has_no_executable_witness() -> None:
    false_checker = Path("/usr/bin/false")
    assert checked_from_screens([], false_checker) == []
    assert checked_from_screen([], "Unknown", 2007, false_checker) is None
    assert checked_from_screen([], "From", 2007, false_checker) == from_screen(
        [], "From", 2007
    )


def test_retained_source_coalescence_splits_attribution_and_from() -> None:
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    root = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = retained(root)
    sites = result["sites"]
    values = list(sites.values())
    assert (
        sum(len(roster) for roster in result["claim_rosters"].values())
        == result["eligible_claim_count"]
    )
    assert all(
        _ticks(roster) == result["sites"][site]["support"]
        for site, roster in result["claim_rosters"].items()
    )
    assert result["feature_count"] == 7244
    assert sum(len(x["support"]) for x in values) == 11159
    assert sum(len(x["phases"]) for x in values) == 1822
    assert sum(sum(b - a + 1 for a, b in x["gaps"]) for x in values) == 37944
    assert sum(x["screened_phases"] for x in values) == 53
    assert sum(len(x["splits"]) for x in values) == 37
    decisions = result["from"]
    assert len(decisions) == 1094
    assert sum(x["bound_supported"] for x in decisions) == 1094
    assert sum(x["other_compatible"] for x in decisions) == 999
    assert sum(x["excluded"] for x in decisions) == 1023
    assert all(x["context_only"] for x in decisions)
    with (
        root / "docs/report/source-relations/sead/interval-sets/sites.csv"
    ).open() as stream:
        by_source = {
            x["source_site_id"]: x["site_uuid"] for x in csv.DictReader(stream)
        }
    assert sites[by_source["3840"]]["gaps"] == [(84, 104)]
    checker = os.environ.get("BIJUX_LRA_SEAD_FROM_CHECKER")
    if checker:
        assert checked_from_screens(result["from_inputs"], Path(checker)) == decisions
        phases = sites[by_source["3840"]]["phases"]
        assert checked_from_screen(phases, "From", 1843, Path(checker)) == from_screen(
            phases, "From", 1843
        )
    a = sites[by_source["3946"]]
    key = next(x for x in a["credit"] if x.endswith(":dating_range:74"))
    assert len(a["support"]) == 32 and a["credit"][key] == Fraction(86, 3)
    assert a["credit"][key] / 32 == Fraction(43, 48)
    assert a["exclusive"][key] == 28
    assert any(
        x[0].endswith(":dating_range:8") and x[1:] == (215, 565, 348)
        for x in sites[by_source["4098"]]["splits"]
    )
