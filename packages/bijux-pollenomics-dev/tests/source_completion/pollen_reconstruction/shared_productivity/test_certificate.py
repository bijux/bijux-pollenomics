"""Exercise finite multiplier brackets against the actual compiled checker."""

from __future__ import annotations

from fractions import Fraction
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity.certificate import (
    Comparison,
    certify,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity.source import (
    inspect_source,
)

ROOT = next(
    path for path in Path(__file__).resolve().parents if (path / "formal").is_dir()
)


def checker() -> Path:
    path = os.environ.get("BIJUX_LRA_SHARED_PRODUCTIVITY_CHECKER")
    if not path:
        pytest.skip("compiled shared productivity checker not supplied")
    return Path(path)


def test_crossing_bound_and_ordered_identity() -> None:
    executable = checker()
    rows = (
        Comparison("left", Fraction(1, 2), Fraction(1, 4)),
        Comparison("right", Fraction(1, 2), Fraction(3, 4)),
    )
    result = certify(rows, executable)
    assert result.lower < Fraction(1, 4) <= result.upper
    assert result.upper - result.lower == Fraction(1, 2**55)
    assert result.multiplier == 1
    assert set(result.lower_witnesses) == {"left", "right"}
    separate = tuple(
        row.cover * (1 - row.archive) / ((1 - row.cover) * row.archive) for row in rows
    )
    assert separate[0] != separate[1]
    assert all(
        row.cover / (row.cover + multiplier * (1 - row.cover)) == row.archive
        for row, multiplier in zip(rows, separate, strict=True)
    )
    swapped = certify(tuple(reversed(rows)), executable)
    assert (swapped.lower, swapped.upper, swapped.multiplier) == (
        result.lower,
        result.upper,
        result.multiplier,
    )
    assert swapped.identities == ("right", "left")
    with pytest.raises(ValueError, match="unique"):
        certify((rows[0], rows[0]), executable)


@pytest.mark.parametrize(
    "q,y,expected",
    ((0, 1, 1), (1, 0, 1), (Fraction(1, 2), 0, 0), (Fraction(1, 2), 1, 0)),
)
def test_closed_and_open_endpoint_refusals(
    q: int | Fraction, y: int, expected: int
) -> None:
    result = certify(
        (Comparison("point", Fraction(q), Fraction(y)),), checker(), iterations=16
    )
    assert result.lower <= expected <= result.upper
    assert result.upper - result.lower == Fraction(1, 2**16)
    assert result.multiplier > 0
    assert result.lower_witnesses == ("point",)


def test_zero_disagreement_and_invalid_inputs_refuse() -> None:
    executable = checker()
    with pytest.raises(ValueError, match="already feasible"):
        certify((Comparison("same", Fraction(1, 2), Fraction(1, 2)),), executable)
    for row in (
        Comparison("bad", Fraction(-1, 2), Fraction(1, 2)),
        Comparison("bad", Fraction(1, 2), Fraction(2)),
        Comparison("", Fraction(1, 2), Fraction(1, 2)),
    ):
        with pytest.raises(ValueError):
            certify((row,), executable)


def test_retained_source_rosters_and_compiled_certificates() -> None:
    executable = os.environ.get("BIJUX_LRA_SHARED_PRODUCTIVITY_CHECKER")
    if not executable:
        pytest.skip("compiled shared productivity checker not supplied")
    result = inspect_source(ROOT, Path(executable))
    assert set(result) == {"Poaceae", "Ulmus"}
    for panel in result.values():
        assert set(panel) == {"all", "779", "830", "880"}
        assert len(panel["all"].identities) == 45
        assert len(set(panel["all"].identities)) == 45
        assert sum(len(panel[grid].identities) for grid in ("779", "830", "880")) == 45
        for bracket in panel.values():
            assert bracket.lower < bracket.upper and bracket.multiplier > 0
            assert bracket.upper - bracket.lower == Fraction(1, 2**55)
            assert set(bracket.lower_witnesses) <= set(bracket.identities)
    assert abs(float(result["Poaceae"]["all"].upper) - 0.48477121) < 1e-7
    assert abs(float(result["Ulmus"]["all"].upper) - 0.28507557) < 1e-7


def test_compiled_checker_refuses_changed_population_and_boundary() -> None:
    import json
    import subprocess

    left = {"q": 1, "r": 1, "y": 1, "d": 4}
    right = {"q": 1, "r": 1, "y": 3, "d": 4}
    payload = {
        "rows": [left, right],
        "mode": 0,
        "left": left,
        "right": right,
        "low": {"n": 1, "d": 8},
        "high": {"n": 1, "d": 4},
        "witness": {"n": 1, "d": 1},
    }
    executable = checker().resolve(strict=True)

    def run(value: object) -> int:
        return subprocess.run(
            [str(executable)],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        ).returncode

    assert run(payload) == 0
    assert run({**payload, "rows": [right]}) != 0
    assert run({**payload, "low": {"n": 1, "d": 4}}) != 0
    assert run({**payload, "witness": {"n": 0, "d": 1}}) != 0
    assert run({**payload, "mode": 9}) != 0
    assert run({**payload, "rows": []}) != 0
    assert run({**payload, "right": {"q": 0, "r": 0, "y": 3, "d": 4}}) != 0


def test_retained_source_refuses_reidentified_and_missing_rows() -> None:
    import json

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity import (
        source,
    )

    snapshots = source._read(ROOT)
    archive = source._archive(snapshots[source.ARCHIVE])
    root = f"{source.ROOT}/{source.PANELS['Poaceae']}"
    report_path = f"{root}/report.json"
    domain_path = f"{root}/window-domain.json"
    report = json.loads(snapshots[report_path])
    report["scientific_assumptions"]["literal_panel"] = ["Poaceae", "Betula"]
    altered = {**snapshots, report_path: json.dumps(report).encode()}
    with pytest.raises(ValueError, match="panel"):
        source._panel(altered, "Poaceae", archive)
    domain = json.loads(snapshots[domain_path])
    domain["windows"][0] = domain["windows"][1]
    altered = {**snapshots, domain_path: json.dumps(domain).encode()}
    with pytest.raises(ValueError, match="identity"):
        source._panel(altered, "Poaceae", archive)
    report = json.loads(snapshots[report_path])
    report["multisite_baseline_windows"].pop()
    altered = {**snapshots, report_path: json.dumps(report).encode()}
    with pytest.raises(ValueError, match="population"):
        source._panel(altered, "Poaceae", archive)
    changed = dict(archive)
    original = next(iter(changed))
    changed.pop(original)
    with pytest.raises(ValueError):
        source._panel(snapshots, "Poaceae", changed)
