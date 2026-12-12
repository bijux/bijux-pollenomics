"""Check a conditional synthesis against exact deposited workbook cells."""

import csv
from fractions import Fraction as F
import hashlib
import importlib
import os
from pathlib import Path
import re
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_parameters.european_synthesis import (
    Estimate,
    literal_estimate,
    matching_groups,
)

ROOT = Path(__file__).resolve().parents[5]
CSV = (
    ROOT
    / "data/validation/pollen-productivity/wieczorek-herzschuh-2020/continental-europe.csv"
)
A1 = "Table_A1_Overview_of_available_studies_and_their_pollen_productivity_estimates_RPPs.xlsx"
V1 = "RPP_Dataset_v1_Table_3_4.xlsx"
V2 = "RPP_Dataset_v2_Table_5_6.xlsx"
A1_SHA = "7601a248be84d364a72b54ab4b4c66d2f7941b132bc22cdb4b7d06105ae0bc06"
V1_SHA = "a1106d3b20f466d40e6c600d7e1b4a8f74a5155f5821a45d9caf2dc419fd7ce8"
V2_SHA = "19a0f6e79770402e0c18e60f48275782d2a2489be35580b94ebd16335b616e31"
CELLS = {"AR39", "AU41", "AY39", "BL41", "BO39", "BT40"}
MEAN, SE, HALF_UNIT = F("4.94"), F("0.44296664"), F("0.000000005")


def test_conditional_match_and_adverse_duplicates() -> None:
    values = [
        ("a", "6.18 ± 0.35"),
        ("b", "4.6 ± 0.7"),
        ("c", "12.38 ± 2.48"),
        ("d", "2.24 ± 0.2"),
        ("e", "2.42 ± 0.39"),
        ("f", "1.82 ± 0.33"),
    ]
    records = [
        literal_estimate(cell, cell, "unspecified", text) for cell, text in values
    ]
    assert matching_groups(records, MEAN, SE, HALF_UNIT) == [tuple(records)]
    assert matching_groups(records, MEAN, F("0.5"), HALF_UNIT) == []
    with pytest.raises(ValueError, match="duplicate"):
        matching_groups(records + [records[0]], MEAN, SE, HALF_UNIT)
    lower = [
        Estimate(str(i), "study", "SD", F(1), F("2.4") if i == 0 else F(0))
        for i in range(6)
    ]
    upper = [
        Estimate(str(i), "study", "SD", F(1), F("3.6") if i == 0 else F(0))
        for i in range(6)
    ]
    assert matching_groups(lower, F(1), F("0.5"), F("0.1")) == [tuple(lower)]
    assert matching_groups(upper, F(1), F("0.5"), F("0.1")) == []
    with pytest.raises(ValueError, match="Unsupported"):
        literal_estimate("x", "study", "SD", "4.6")


def test_retained_european_coverage_and_ulmus_absence() -> None:
    with CSV.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    for version in ("v1", "v2"):
        selected = [row for row in rows if row["dataset_version"] == version]
        assert len(selected) == 55
        assert len({row["taxon"] for row in selected}) == 55
        assert sum(bool(row["rpp"]) for row in selected) == 34
        assert sum(bool(row["rpp_se"]) for row in selected) == 33
        assert (
            sum(
                all(row[k] for k in ("rpp", "rpp_se", "fall_speed_m_s"))
                for row in selected
            )
            == 32
        )
        ulmus = next(row for row in selected if row["taxon"] == "Ulmus")
        assert ulmus["n_estimates"] == "0" and not ulmus["rpp"] and not ulmus["rpp_se"]
        assert abs(F(ulmus["fall_speed_m_s"]) - F("0.032")) < F("1e-16")
    birch = next(
        row
        for row in rows
        if row["dataset_version"] == "v2" and row["taxon"] == "Betula"
    )
    assert birch["n_estimates"] == "6" and abs(F(birch["rpp"]) - MEAN) < F("1e-14")
    assert abs(F(birch["rpp_se"]) - SE) < F("1e-14")


def test_deposited_source_replay_when_selected() -> None:
    selected = os.environ.get("BIJUX_RPP_SOURCE_ROOT")
    if selected is None:
        pytest.skip("deposited source workbooks not selected")
    openpyxl: Any = importlib.import_module("openpyxl")
    root = Path(selected)
    for name, digest in ((A1, A1_SHA), (V1, V1_SHA), (V2, V2_SHA)):
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest
    workbook = openpyxl.load_workbook(root / A1, read_only=True, data_only=True)
    try:
        sheet = workbook["Table A1 Compilation"]
        assert [sheet.cell(row, 2).value for row in (39, 40, 41)] == ["Betula"] * 3
        candidates = []
        for column in range(1, sheet.max_column + 1):
            if sheet.cell(3, column).value != "Europe":
                continue
            for row in (39, 40, 41):
                cell = sheet.cell(row, column)
                value = cell.value
                if isinstance(value, str) and re.fullmatch(
                    r"\s*[0-9.]+\s*±\s*[0-9.]+\s*", value
                ):
                    candidates.append(
                        literal_estimate(
                            cell.coordinate,
                            str(sheet.cell(7, column).value),
                            str(sheet.cell(11, column).value),
                            value,
                        )
                    )
        assert len(candidates) == 27
        matches = matching_groups(candidates, MEAN, SE, HALF_UNIT)
        assert len(matches) == 1 and {item.cell for item in matches[0]} == CELLS
        assert len({item.study for item in matches[0]}) == 6
        assert {item.uncertainty_label for item in matches[0]} == {
            "0",
            "SE (given by Mazier et al. 2012)",
            "SD",
            "SD (SE according to Mazier et al. 2012)",
        }
    finally:
        workbook.close()
    workbook = openpyxl.load_workbook(root / V1, read_only=True, data_only=True)
    try:
        sheet = workbook["Table 3+4 RPP v1"]
        assert [sheet[cell].value for cell in ("B12", "K12", "L12", "M12", "N12")] == [
            "Ulmus",
            0,
            None,
            None,
            0.032,
        ]
        assert [sheet[cell].value for cell in ("B22", "K22", "L22", "M22")] == [
            "Betula",
            8,
            5.6725,
            0.33503914,
        ]
    finally:
        workbook.close()
    workbook = openpyxl.load_workbook(root / V2, read_only=True, data_only=True)
    try:
        sheet = workbook["Table 5+6 RPP v2"]
        assert [sheet[cell].value for cell in ("B22", "K22", "L22", "M22")] == [
            "Betula",
            6,
            4.94,
            0.44296664,
        ]
        assert [sheet[cell].value for cell in ("B13", "K13", "L13", "M13", "N13")] == [
            "Ulmus",
            0,
            None,
            None,
            0.032,
        ]
    finally:
        workbook.close()
    for name, digest in ((A1, A1_SHA), (V1, V1_SHA), (V2, V2_SHA)):
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest
