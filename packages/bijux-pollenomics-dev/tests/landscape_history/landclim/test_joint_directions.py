"""Paired whole-cell direction, weighting and missing-support controls."""

from __future__ import annotations

from collections import Counter
import csv
from fractions import Fraction
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.joint_directions import (
    clusters,
    sign,
    summarize,
    weighted_quantile,
)
from bijux_pollenomics_dev.landscape_history.landclim.joint_directions_publication import (
    calculate,
    publish,
    verify_publication,
)

from .classification_receipt import assert_current_classification_receipt


def _row(
    key: str, longitude: float, latitude: float, ol: float, al: float, weight: float = 1
) -> dict[str, object]:
    return {
        "grid_id": key,
        "longitude": longitude,
        "latitude": latitude,
        "ol_change": ol,
        "al_change": al,
        "remainder_change": ol - al,
        "ol_sign": sign(ol),
        "al_sign": sign(al),
        "weight_km2": weight,
    }


def test_exact_ties_and_precision_sensitivity_are_distinct() -> None:
    assert sign(0, tolerance=0.001) == "tie"
    assert sign(0.0005, tolerance=0.001) == "ambiguous"
    assert sign(-0.002, tolerance=0.001) == "decrease"
    with pytest.raises(ValueError):
        sign(float("nan"))


def test_weighted_median_handles_dominant_and_exact_tie() -> None:
    assert weighted_quantile([(0.0, 9.0), (10.0, 1.0)], Fraction(1, 2)) == 0
    assert weighted_quantile([(0.0, 1.0), (10.0, 1.0)], Fraction(1, 2)) == 5
    with pytest.raises(ValueError):
        weighted_quantile([(0.0, -1.0)], Fraction(1, 2))


def test_mean_and_median_can_have_opposite_directions() -> None:
    rows = [
        _row("a", 12, 56, -2, -1, 1),
        _row("b", 13, 56, 1, 1, 1),
        _row("c", 14, 56, 1, 1, 1),
    ]
    metrics = summarize(rows)["metrics"]["ol_change"]
    assert metrics["mean_pp"] == 0
    assert metrics["median_pp"] == 1
    rows[0] = _row("a", 12, 56, -4, -1, 1)
    assert summarize(rows)["metrics"]["ol_change"]["mean_pp"] < 0
    assert summarize(rows)["metrics"]["ol_change"]["median_pp"] > 0


def test_clustering_never_bridges_an_unavailable_cell() -> None:
    rows = [
        _row("a", 10, 56, 1, -1),
        _row("b", 12, 56, 1, -1),
        _row("c", 11, 57, -1, 1),
    ]
    assert sorted(clusters(rows, corners=False).values()) == [["a"], ["b"], ["c"]]
    assert list(clusters(rows, corners=True).values()) == [["a", "b", "c"]]


def test_concordant_clusters_exclude_ties_and_discordance() -> None:
    rows = [
        _row("a", 10, 56, 1, 1),
        _row("b", 11, 56, -1, -1),
        _row("c", 12, 56, 0, 1),
        _row("d", 13, 56, 1, -1),
    ]
    assert list(clusters(rows, corners=False, concordant=True).values()) == [["a", "b"]]


def test_retained_paired_results_and_missing_support(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[5]
    result = calculate(root)
    output = root / "reports/science/swedish-landscape-history/joint-directions"
    current_receipt = tmp_path / "current-receipt.json"
    current_receipt.write_text(json.dumps(result))
    assert_current_classification_receipt(
        current_receipt, output / "receipt.json", root
    )
    with (output / "joint-directions.csv").open(newline="", encoding="utf-8") as stream:
        exported = list(csv.DictReader(stream))
    assert len(exported) == len(result["rows"])
    assert all(row["ol_change"] == "" for row in exported if row["status"] != "paired")
    figure = ET.parse(output / "quadrant-map.svg").getroot()
    assert figure.attrib["role"] == "img" and figure.attrib["aria-label"]
    symbols = {"increase": "+", "decrease": "-", "tie": "0"}
    expected_symbols = Counter(
        symbols[row["ol_sign"]] + symbols[row["al_sign"]]
        if row["status"] == "paired"
        else "NA"
        for row in result["rows"]
        if row["cohort"] == "fixed_recent"
    )
    rendered = Counter(
        element.text for element in figure.findall("{http://www.w3.org/2000/svg}text")
    )
    assert all(rendered[symbol] == count for symbol, count in expected_symbols.items())
    assert {key: value["count"] for key, value in result["cohorts"].items()} == {
        "fixed_recent": 21,
        "endpoint_pair": 24,
        "both_high": 11,
    }
    rows = [
        row
        for row in result["rows"]
        if row["cohort"] == "fixed_recent" and row["status"] == "paired"
    ]
    assert Counter(row["ol_sign"] for row in rows) == {"decrease": 11, "increase": 10}
    assert Counter(row["al_sign"] for row in rows) == {
        "decrease": 12,
        "tie": 6,
        "increase": 3,
    }
    assert Counter(sign(row["remainder_change"]) for row in rows) == {
        "decrease": 9,
        "increase": 12,
    }
    controls = {row["grid_id"]: row for row in rows}
    assert (controls["832"]["ol_sign"], controls["832"]["al_sign"]) == (
        "increase",
        "decrease",
    )
    assert (controls["980"]["ol_sign"], controls["980"]["al_sign"]) == (
        "decrease",
        "increase",
    )
    for row in rows:
        assert row["ol_change"] == row["ol_younger"] - row["ol_older"]
    with (
        root / "reports/science/swedish-landscape-history/cell-dispositions.csv"
    ).open(newline="", encoding="utf-8") as stream:
        original = {
            (row["grid_id"], row["younger_bp"], row["older_bp"]): row
            for row in csv.DictReader(stream)
        }
    for row in rows:
        younger = original[(row["grid_id"], "0", "100")]
        older = original[(row["grid_id"], "100", "350")]
        assert row["ol_change"] == float(younger["source_OL"]) - float(
            older["source_OL"]
        )
        assert row["al_change"] == float(younger["source_AL"]) - float(
            older["source_AL"]
        )
    missing = [row for row in result["rows"] if row["status"] != "paired"]
    assert missing and all(
        row["ol_change"] is None and row["al_change"] is None for row in missing
    )
    fixed = result["cohorts"]["fixed_recent"]
    assert sum(len(ids) for ids in fixed["joint_sign_members"].values()) == 21
    assert all(not ids for ids in fixed["band_joint_sign_members"]["64–67°N"].values())
    assert "67–70°N" in fixed["band_opposes_overall"]["ol_change"]
    assert all(
        row["ol_uncertainty_sign"] == row["al_uncertainty_sign"] == "unresolved"
        for row in rows
    )
    assert fixed["uncertainty_qualified_joint_members"] == {
        "unresolved/unresolved": sorted(row["grid_id"] for row in rows)
    }
    assert fixed["uncertainty_qualified_margins"] == {
        "ol": {"unresolved": 21},
        "al": {"unresolved": 21},
    }


def test_generated_members_are_byte_bound_to_publication() -> None:
    root = Path(__file__).resolve().parents[5]
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory(
        prefix="paired-cell-directions-", dir=artifacts
    ) as directory:
        generated = Path(directory) / "generated"
        publish(root, generated)
        retained = root / "reports/science/swedish-landscape-history/joint-directions"
        assert_current_classification_receipt(
            generated / "receipt.json", retained / "receipt.json", root
        )
        for name in ("joint-directions.csv", "quadrant-map.svg"):
            assert (generated / name).read_bytes() == (retained / name).read_bytes()
        # The exact historical-member reader must not relabel current producer bytes.
        with pytest.raises(ValueError, match="receipt.json"):
            verify_publication(root, generated)
        (generated / "receipt.json").write_bytes(
            (retained / "receipt.json").read_bytes()
        )
        verify_publication(root, generated)
        for name in ("joint-directions.csv", "quadrant-map.svg", "receipt.json"):
            path = generated / name
            original = path.read_bytes()
            path.write_bytes(original + b"altered")
            with pytest.raises(ValueError, match=name):
                verify_publication(root, generated)
            path.write_bytes(original)
        verify_publication(root, generated)
