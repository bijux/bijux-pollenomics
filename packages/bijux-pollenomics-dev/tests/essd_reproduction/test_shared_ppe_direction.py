"""Bind a conditional sign comparison to one retained two-window panel."""

from fractions import Fraction
import hashlib
import json
from math import lcm
from pathlib import Path

import pytest

from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

ROOT = Path(__file__).resolve().parents[4]
SOURCE = (
    ROOT
    / "docs/report/pollen-reconstruction/swedish-static-basin-scenarios/report.json"
)
SOURCE_SHA = "8ccd776179ab48e1cd5258086046ed0cf58281482aecd83595800c83275790dd"


def test_retained_abb_two_window_sign_uses_common_ppe_and_response() -> None:
    raw = SOURCE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SOURCE_SHA
    report = json.loads(raw)
    matches = [row for row in report["cores"] if row["metadata_code"] == "ABB"]
    assert len(matches) == 1
    core = matches[0]
    assert (core["native_dataset_id"], core["chronology_id"]) == (19913, 11516)
    assert core["parameter_taxa"] == ["Betula", "Pinus sylvestris"]
    geometry = [
        row for row in core["quadrature"] if row["profile"] == "metadata_radius_wind_3"
    ]
    assert len(geometry) == 1
    factors = geometry[0]["factors"][0]
    rows = {
        (row["younger_cal_bp"], row["older_cal_bp_exclusive"]): row
        for row in core["results"]
        if row["profile"] == "metadata_radius_wind_3"
    }
    assert len(rows) == core["occupied_window_count"]
    first, second = rows[(0.0, 100.0)], rows[(100.0, 350.0)]
    assert len(factors) == len(core["ppe"]) == 2
    assert all(value > 0 for value in (*factors, *core["ppe"]))
    assert all(
        len(row["counts"]) == 1
        and len(row["counts"][0]) == 2
        and all(type(value) is int and value >= 0 for value in row["counts"][0])
        and sum(row["counts"][0]) > 0
        for row in (first, second)
    )
    a, b = [
        Fraction(value, 1) / Fraction(float(k))
        for value, k in zip(first["counts"][0], factors, strict=True)
    ]
    c, d = [
        Fraction(value, 1) / Fraction(float(k))
        for value, k in zip(second["counts"][0], factors, strict=True)
    ]
    fractions = (a, b, c, d)
    denominator = lcm(*(value.denominator for value in fractions))
    assert denominator > 0
    scaled = tuple(int(value * denominator) for value in fractions)
    assert all(
        Fraction(value, denominator) == original
        for value, original in zip(scaled, fractions, strict=True)
    )
    natural_a, natural_b, natural_c, natural_d = scaled
    assert natural_c * natural_b < natural_a * natural_d
    assert not natural_a * natural_d < natural_c * natural_b
    assert not natural_a * natural_b < natural_a * natural_b
    for ppe in (core["ppe"], [1.0, 1.0], [50.0, 1.0]):
        left = (
            reveals_cover(first["counts"][0], ppe, factors, round_digits=None)[0] / 100
        )
        right = (
            reveals_cover(second["counts"][0], ppe, factors, round_digits=None)[0] / 100
        )
        assert right < left
        if ppe is core["ppe"]:
            assert left == pytest.approx(first["cover"][0], abs=1e-14)
            assert right == pytest.approx(second["cover"][0], abs=1e-14)
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA
