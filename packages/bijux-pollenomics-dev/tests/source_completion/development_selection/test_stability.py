"""Exact score-box thresholds and the retained selector boundary."""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

import pytest

from bijux_pollenomics_dev.source_completion.development_selection import retained
from bijux_pollenomics_dev.source_completion.development_selection.stability import (
    assess,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "configs").is_dir()
)


@pytest.mark.parametrize("competitor,expected_tie", [("a", "a"), ("c", "b")])
def test_tie_boundary_respects_candidate_order(
    competitor: str, expected_tie: str
) -> None:
    """A tie can change or retain the winner according to the original key rule."""
    winner, rival = ("b", "site"), (competitor, "site")
    result = assess(
        {winner: Fraction(1, 4), rival: Fraction(3, 4)}, {winner: winner, rival: rival}
    )
    assert result.radius == Fraction(1, 4)
    assert result.tie_winner == (expected_tie, "site")
    assert result.change_winner == rival
    assert result.change_epsilon is not None
    assert all(
        abs(score - {winner: Fraction(1, 4), rival: Fraction(3, 4)}[key])
        <= result.change_epsilon
        for key, score in result.change_scores
    )


def test_alias_equality_ties_and_absent_candidates() -> None:
    """Aliases cannot move independently; missing scores are never guessed."""
    a, alias, b = ("a", "m"), ("alias", "m"), ("b", "m")
    scores = {a: Fraction(1, 4), alias: Fraction(1, 4), b: Fraction(1, 2)}
    groups = {a: a, alias: a, b: b}
    result = assess(scores, groups)
    assert result.radius == Fraction(1, 8)
    assert dict(result.tie_scores)[a] == dict(result.tie_scores)[alias]
    assert dict(result.change_scores)[a] == dict(result.change_scores)[alias]
    assert assess({a: scores[a], alias: scores[alias]}, {a: a, alias: a}).radius is None
    with pytest.raises(ValueError, match="matched"):
        assess(scores, {a: a})
    with pytest.raises(ValueError, match="different"):
        assess({**scores, alias: Fraction(1, 3)}, groups)
    tied = assess({a: Fraction(1, 4), b: Fraction(1, 4)}, {a: a, b: b})
    assert tied.radius == 0 and tied.tie_winner == a and tied.change_winner == b


def test_actual_retained_report_and_source_identities() -> None:
    """Recheck all frozen rankings and original selector identity."""
    result = retained.retained_stability(ROOT)
    report = json.loads((ROOT / retained.REPORT).read_bytes())
    assert len(result["choices"]) == 15
    assert result["historical_replay_status"] == "not_requalified"
    assert "/Users/" not in json.dumps(result)
    for account, original in zip(result["choices"], report["choices"], strict=True):
        assert account["outer_target"] == original["outer_target"]
        assert tuple(account["winner"]) == (
            original["selected_pair"]["candidate_id"],
            original["selected_pair"]["spatial_id"],
        )
        assert Fraction(account["radius"]) >= 0
        assert account["change_winner"] != account["winner"]
    assert result["selector_sha256"] == retained.SELECTOR_SHA256
    assert result["source_epoch"] == retained.SOURCE_EPOCH


def test_source_and_epoch_drift_refuse(monkeypatch: pytest.MonkeyPatch) -> None:
    """Changed report, selector or declared epoch cannot inherit the receipt."""
    (ROOT / "artifacts").mkdir(exist_ok=True)
    with TemporaryDirectory(
        prefix="selection-stability-source-", dir=ROOT / "artifacts"
    ) as directory:
        root = Path(directory)
        for name in (retained.REPORT, retained.PROTOCOL, retained.SELECTOR):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        selector = root / retained.SELECTOR
        selector.write_bytes(selector.read_bytes() + b"\n")
        with pytest.raises(ValueError, match="selector or protocol identity"):
            retained.retained_stability(root)
        selector.write_bytes((ROOT / retained.SELECTOR).read_bytes())
        report = root / retained.REPORT
        report.write_bytes(report.read_bytes() + b" ")
        with pytest.raises(ValueError, match="report identity"):
            retained.retained_stability(root)
    monkeypatch.setattr(retained, "SOURCE_EPOCH", "0" * 40)
    with pytest.raises(ValueError, match="epoch"):
        retained.retained_stability(ROOT)


def test_actual_selector_agrees_with_tied_and_changed_group_witness() -> None:
    """Apply the rational witness to the actual selector's fourteen-inner rows."""
    fixture = runpy.run_path(
        str(
            ROOT
            / "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_development_setting_selection.py"
        )
    )
    value = fixture["unit"]()
    baseline = fixture["choose"](value)
    rows = [row for row in baseline["ranking"] if row["status"] == "complete"]
    scores = {
        (row["candidate_id"], row["spatial_id"]): Fraction.from_float(
            row["mean_inner_total_variation"]
        )
        for row in rows
    }
    groups = {
        (row["candidate_id"], row["spatial_id"]): (
            row["source_candidate_id"],
            row["spatial_id"],
        )
        for row in rows
    }
    result = assess(scores, groups)
    assert result.winner == (
        baseline["selected_pair"]["candidate_id"],
        baseline["selected_pair"]["spatial_id"],
    )
    assert result.radius == 0
    for witness, expected in (
        (result.tie_scores, result.tie_winner),
        (result.change_scores, result.change_winner),
    ):
        per_group = {}
        for key, score in witness:
            represented = float(score)
            assert Fraction.from_float(represented) == score
            per_group[groups[key]] = represented
        for key, row in value[3].items():
            row["metrics"]["total_variation"] = per_group[key[:2]]
        selected = fixture["choose"](value)["selected_pair"]
        assert (selected["candidate_id"], selected["spatial_id"]) == expected


@pytest.mark.parametrize(
    ("alteration", "message"),
    [
        ("missing", "candidate roster"),
        ("alias", "different represented scores"),
        ("selected_source", "selected pair"),
        ("epoch", "source epoch"),
    ],
)
def test_reidentified_inconsistent_report_refuses(
    alteration: str, message: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A newly supplied digest does not make inconsistent contents admissible."""
    import hashlib

    (ROOT / "artifacts").mkdir(exist_ok=True)
    with TemporaryDirectory(
        prefix="selection-inconsistent-report-", dir=ROOT / "artifacts"
    ) as directory:
        root = Path(directory)
        for name in (retained.REPORT, retained.PROTOCOL, retained.SELECTOR):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        report_path = root / retained.REPORT
        data = json.loads(report_path.read_bytes())
        if alteration == "missing":
            data["choices"][0]["ranking"].pop()
        elif alteration == "alias":
            row = next(
                row
                for row in data["choices"][0]["ranking"]
                if row.get("eligibility") == "source_equivalent_alias"
            )
            row["mean_inner_total_variation"] += 0.01
        elif alteration == "selected_source":
            data["choices"][0]["selected_pair"]["source_candidate_id"] = "foreign"
        else:
            data["source_epoch"] = "0" * 40
        body = json.dumps(data).encode()
        report_path.write_bytes(body)
        monkeypatch.setattr(retained, "REPORT_SHA256", hashlib.sha256(body).hexdigest())
        with pytest.raises(ValueError, match=message):
            retained.retained_stability(root)
