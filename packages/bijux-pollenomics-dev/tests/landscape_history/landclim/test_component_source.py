"""Source-bound controls for represented component changes."""

import csv
from math import fsum
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.component_source import (
    source_components,
)


def test_retained_southern_components_and_omissions() -> None:
    root = Path(__file__).resolve().parents[5]
    report = source_components(root)
    row = next(
        r
        for r in report["rows"]
        if r["cohort"] == "fixed_recent" and r["south_latitude"] == 55
    )
    assert len(row["grid_ids"]) == 8
    assert row["ol_change_pp"] == pytest.approx(-11.315657021294161)
    assert row["al_change_pp"] == pytest.approx(-3.117853121134901)
    assert row["noncereal_change_pp"] == pytest.approx(-8.19780390015926)
    # The separately retained source-cell table supplies an independent calculation.
    with (
        root / "reports/science/swedish-landscape-history/paired-source-cells.csv"
    ).open(newline="", encoding="utf-8") as stream:
        source_rows = list(csv.DictReader(stream))
    by_key = {(r["grid_id"], r["window_bp1950"]): r for r in source_rows}
    assert len(by_key) == 16
    denominator = fsum(
        float(by_key[grid, "100-350 BP"]["weight_km2"]) for grid in row["grid_ids"]
    )
    for source_key, output_key in (
        ("OL", "ol_change_pp"),
        ("AL", "al_change_pp"),
        ("Secale", "rye_change_pp"),
        ("Cerealia.t", "other_cereal_change_pp"),
    ):
        independent = (
            fsum(
                float(by_key[grid, "100-350 BP"]["weight_km2"])
                * (
                    float(by_key[grid, "0-100 BP"][source_key])
                    - float(by_key[grid, "100-350 BP"][source_key])
                )
                for grid in row["grid_ids"]
            )
            / denominator
        )
        assert row[output_key] == pytest.approx(independent, abs=1e-10)
    assert row["rye_change_pp"] + row["other_cereal_change_pp"] == pytest.approx(
        row["al_change_pp"]
    )
    assert row["al_change_pp"] - row["rye_change_pp"] - row[
        "other_cereal_change_pp"
    ] == pytest.approx(row["cereal_closure_change_pp"], abs=1e-12)
    assert row["other_open_change_pp"] - row["herb_change_pp"] == pytest.approx(
        row["open_closure_change_pp"], abs=1e-12
    )
    assert row["heath_change_pp"] + row["other_open_change_pp"] == pytest.approx(
        row["noncereal_change_pp"]
    )
    assert row["level_term_pp"] + row["mix_term_pp"] == pytest.approx(
        row["al_change_pp"]
    )
    omitted = {
        r["omitted_grid_id"]: r for r in report["southern_fixed_recent_leave_one_out"]
    }
    assert set(omitted) == set(row["grid_ids"])
    for excluded, result in omitted.items():
        remaining = [grid for grid in row["grid_ids"] if grid != excluded]
        retained_weight = fsum(
            float(by_key[grid, "100-350 BP"]["weight_km2"]) for grid in remaining
        )
        assert result["weight_km2"] == pytest.approx(retained_weight, abs=1e-7)
        assert set(result["grid_ids"]) == set(remaining)
        for source_key, output_key in (
            ("Secale", "rye_change_pp"),
            ("Cerealia.t", "other_cereal_change_pp"),
        ):
            independent = (
                fsum(
                    float(by_key[grid, "100-350 BP"]["weight_km2"])
                    * (
                        float(by_key[grid, "0-100 BP"][source_key])
                        - float(by_key[grid, "100-350 BP"][source_key])
                    )
                    for grid in remaining
                )
                / retained_weight
            )
            assert result[output_key] == pytest.approx(independent, abs=1e-10)
    assert {
        key for key, value in omitted.items() if value["other_cereal_change_pp"] > 0
    } == {"779", "878"}
    cell_829 = next(r for r in report["individual_cells"] if r["grid_ids"] == ["829"])
    assert cell_829["al_change_pp"] == pytest.approx(-16.19, abs=0.01)
    assert cell_829["ol_change_pp"] == pytest.approx(-15.08, abs=0.01)
    assert cell_829["noncereal_change_pp"] == pytest.approx(1.11, abs=0.01)
    missing = next(
        r
        for r in report["rows"]
        if r["cohort"] == "fixed_recent" and r["south_latitude"] == 64
    )
    assert missing["status"] == "unavailable" and "ol_change_pp" not in missing
