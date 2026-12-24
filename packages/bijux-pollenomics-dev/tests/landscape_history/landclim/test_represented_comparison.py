"""Verify represented-cell comparison against retained source rows."""

import csv
from math import cos, pi, radians, sin
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.represented_comparison import (
    represented_comparison,
)


def test_retained_rosters_and_weighted_changes() -> None:
    """Match all source identities and independently recompute each displayed mean."""
    root = Path(__file__).resolve().parents[5]
    result = represented_comparison(root)
    unavailable = [
        row
        for row in result["support"]
        if row["grid_id"] == "1285"
        and row["younger_bp"] == 0
        and row["older_bp"] == 100
    ]
    assert len(unavailable) == 1
    assert unavailable[0]["status"] == "no_data"
    assert unavailable[0]["source_OL"] is None and unavailable[0]["source_AL"] is None
    expected = {
        "fixed_recent": (21, -5.114929, -1.683120),
        "endpoint_pair": (24, -5.140942, -1.502404),
        "both_high": (11, -10.329917, -2.538726),
    }
    expected_ids = {
        "fixed_recent": "1030 1031 1082 1128 1178 1180 1386 1387 1434 1436 779 829 830 831 832 878 880 882 927 929 980",
        "endpoint_pair": "1030 1031 1079 1082 1128 1178 1180 1235 1336 1386 1387 1434 1436 779 829 830 831 832 878 880 882 927 929 980",
        "both_high": "1030 1434 779 829 830 831 832 878 880 882 980",
    }
    for name, ids in expected_ids.items():
        assert set(result["cohorts"][name]["grid_ids"]) == set(ids.split())
    source_path = (
        root / "reports/science/swedish-landscape-history/cell-dispositions.csv"
    )
    with source_path.open(newline="", encoding="utf-8") as stream:
        direct = {
            (row["grid_id"], row["younger_bp"], row["older_bp"]): row
            for row in csv.DictReader(stream)
        }
    ids = result["cohorts"]["fixed_recent"]["grid_ids"]
    numerator = 0.0
    denominator = 0.0
    for key in ids:
        young, old = direct[key, "0", "100"], direct[key, "100", "350"]
        assert young["status"] == old["status"] == "eligible"
        weight = (
            6371.0088**2
            * (pi / 180)
            * 2
            * sin(radians(0.5))
            * cos(radians(float(young["latitude"])))
        )
        numerator += weight * (float(young["source_OL"]) - float(old["source_OL"]))
        denominator += weight
    assert numerator / denominator == pytest.approx(
        result["cohorts"]["fixed_recent"]["metrics"]["source_OL"]["change_pp"]
    )
    for name, (count, ol, cereals) in expected.items():
        cohort = result["cohorts"][name]
        members = cohort["members"]
        assert len(members) == count
        assert sorted(row["grid_id"] for row in members) == cohort["grid_ids"]
        assert cohort["metrics"]["source_OL"]["change_pp"] == pytest.approx(
            ol, abs=1e-5
        )
        assert cohort["metrics"]["source_AL"]["change_pp"] == pytest.approx(
            cereals, abs=1e-5
        )
        for metric in ("source_OL", "source_AL"):
            numerator = sum(
                row["weight_km2"] * (row[metric]["younger"] - row[metric]["older"])
                for row in members
            )
            denominator = sum(row["weight_km2"] for row in members)
            assert cohort["metrics"][metric]["change_pp"] == pytest.approx(
                numerator / denominator
            )
            witness = cohort["metrics"][metric]
            if witness["exclusion_status"] == "strict_reversal":
                omitted = set(witness["omitted_grid_ids"])
                retained = [row for row in members if row["grid_id"] not in omitted]
                assert retained
                retained_change = sum(
                    row["weight_km2"] * (row[metric]["younger"] - row[metric]["older"])
                    for row in retained
                ) / sum(row["weight_km2"] for row in retained)
                assert retained_change == pytest.approx(witness["retained_change_pp"])
                assert retained_change * witness["change_pp"] < 0
    assert (
        sum(
            55 <= row["latitude_degrees"] < 58
            for row in result["cohorts"]["both_high"]["members"]
        )
        == 8
    )


def test_foreign_repository_refused(tmp_path: Path) -> None:
    """The loaded direct calculation owners must belong to the requested checkout."""
    with pytest.raises(
        ValueError, match="Calculation owner outside requested checkout"
    ):
        represented_comparison(tmp_path)


def test_detects_source_mismatch_after_diagnostic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A post-diagnostic identity mismatch is refused without changing source files."""
    from bijux_pollenomics_dev.landscape_history.landclim import (
        represented_comparison as module,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.paired_sensitivity import (
        diagnostic as actual,
    )

    def mismatched(root: Path) -> dict[str, Any]:
        receipt = actual(root)
        receipt["input_sha256"] = dict(receipt["input_sha256"])
        path = next(iter(receipt["input_sha256"]))
        receipt["input_sha256"][path] = "0" * 64
        return receipt

    monkeypatch.setattr(module, "diagnostic", mismatched)
    with pytest.raises(ValueError, match="Source changed while calculating"):
        module.represented_comparison(Path(__file__).resolve().parents[5])


def test_detects_mutated_source_fixture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A real changed fixture is refused at the post-calculation source check."""
    from bijux_pollenomics_dev.landscape_history.landclim import (
        represented_comparison as module,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
        SOURCE,
        load_cells,
    )

    root = Path(__file__).resolve().parents[5]
    source = (root / SOURCE).resolve()
    fixture = tmp_path / "source.geojson"
    fixture.write_bytes(source.read_bytes())
    original_read = Path.read_bytes
    switched = False

    def read_bytes(path: Path) -> bytes:
        if switched and path.resolve() == source:
            return original_read(fixture)
        return original_read(path)

    def load_then_mutate(repo: Path) -> Any:
        nonlocal switched
        cells = load_cells(repo)
        fixture.write_bytes(fixture.read_bytes() + b" ")
        switched = True
        return cells

    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    monkeypatch.setattr(module, "load_cells", load_then_mutate)
    with pytest.raises(ValueError, match="Source changed while calculating"):
        module.represented_comparison(root)
