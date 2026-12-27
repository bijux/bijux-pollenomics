"""Check cereal fractions on identical positive-open-land support."""

from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import numpy as np
import pytest

from bijux_pollenomics_dev.landscape_history.landclim.cereal_share import summarize


def test_weighted_estimands_and_scale_invariance() -> None:
    rows = [(2.0, 20.0, 10.0), (1.0, 10.0, 8.0)]
    result = summarize(rows)
    assert result["ratio_of_weighted_covers_percent"] == pytest.approx(100 * 28 / 50)
    assert result["weighted_mean_cell_ratio_percent"] == pytest.approx(60)
    scaled = summarize([(w, ol * 3, al * 3) for w, ol, al in rows])
    assert scaled == result


def test_zero_denominator_is_excluded_and_never_imputed() -> None:
    result = summarize([(1.0, 0.0, 0.0), (3.0, 20.0, 10.0)])
    assert result["zero_denominator_area_km2"] == 1.0
    assert result["positive_denominator_area_km2"] == 3.0
    assert result["weighted_mean_cell_ratio_percent"] == 50.0
    assert summarize([(1.0, 0.0, 0.0)])["ratio_of_weighted_covers_percent"] is None


def test_no_source_rows_preserve_missing_estimands_and_zero_accounted_area() -> None:
    assert summarize([]) == {
        "positive_denominator_area_km2": 0.0,
        "zero_denominator_area_km2": 0.0,
        "ratio_of_weighted_covers_percent": None,
        "weighted_mean_cell_ratio_percent": None,
    }


def test_actual_public_mean_ingress_refuses_boolean_before_float_conversion() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
        _numbers,
        load_cells,
    )

    root = Path(__file__).resolve().parents[5]
    cell = next(cell for cell in load_cells(root) if cell.status == "eligible")
    current: dict[str, object] = dict(cell.estimates)
    current["AL"] = False
    with pytest.raises(ValueError, match="Published values must be numeric"):
        _numbers(current)


@pytest.mark.parametrize(
    "area,open_land,cereal,expected",
    [(1e308, 1.0, 1.0, 100.0), (5e-324, 0.5, 0.25, 50.0)],
)
def test_extreme_finite_support_preserves_both_percentages(
    area: float, open_land: float, cereal: float, expected: float
) -> None:
    result = summarize([(area, open_land, cereal)])
    assert result["ratio_of_weighted_covers_percent"] == expected
    assert result["weighted_mean_cell_ratio_percent"] == expected


def test_unrepresentable_area_and_positive_percentage_refuse() -> None:
    with pytest.raises(ValueError, match="area is not representable"):
        summarize([(1e308, 1.0, 1.0), (1e308, 1.0, 1.0)])
    with pytest.raises(ValueError, match="percentage is not representable"):
        summarize([(1e308, 1.0, 0.0), (5e-324, 1.0, 1.0)])


@pytest.mark.parametrize("open_land", [Decimal(0), Decimal(1)])
def test_unrepresentable_positive_area_refuses_in_either_group(
    open_land: Decimal,
) -> None:
    row = (Decimal("1e-1000"), open_land, open_land)
    with pytest.raises(ValueError, match="area is not representable"):
        summarize([cast(tuple[float, float, float], row)])


@pytest.mark.parametrize("scalar", [np.float32, np.longdouble])
def test_numpy_scalars_preserve_unequal_weight_estimands(scalar: Any) -> None:
    rows = [
        (scalar("0.1"), scalar("0.7"), scalar("0.2")),
        (scalar("0.3"), scalar("0.4"), scalar("0.1")),
    ]
    exact = [
        tuple(Fraction(*value.as_integer_ratio()) for value in row) for row in rows
    ]
    ratio = (
        100 * sum(w * al for w, ol, al in exact) / sum(w * ol for w, ol, al in exact)
    )
    mean = 100 * sum(w * al / ol for w, ol, al in exact) / sum(w for w, ol, al in exact)
    result = summarize(rows)
    assert result["ratio_of_weighted_covers_percent"] == float(ratio)
    assert result["weighted_mean_cell_ratio_percent"] == float(mean)


@pytest.mark.parametrize(
    "row", [(1, 0, 1), (1, -1, 0), (1, 1, 2), (0, 1, 1), (1, float("nan"), 0)]
)
def test_invalid_cover_or_weight_is_refused(row: tuple[float, float, float]) -> None:
    with pytest.raises(ValueError):
        summarize([row])


@pytest.mark.parametrize("index", range(3))
@pytest.mark.parametrize("value", [True, False, np.bool_(True), "1", None, 1j])
def test_nonnumeric_and_boolean_cover_scalars_refuse(index: int, value: object) -> None:
    row: list[object] = [1.0, 1.0, 1.0]
    row[index] = value
    with pytest.raises(ValueError, match="Invalid area or nested modeled cover"):
        summarize([cast(tuple[float, float, float], tuple(row))])


@pytest.mark.parametrize("scalar", [int, float, Decimal, Fraction])
def test_real_scalar_zero_remains_observed_not_missing(scalar: Any) -> None:
    result = summarize([(scalar(1), scalar(1), scalar(0))])
    assert result["ratio_of_weighted_covers_percent"] == 0.0
    assert result["weighted_mean_cell_ratio_percent"] == 0.0


def test_public_source_fixed_band_controls() -> None:
    import os
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.cereal_share import report

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    rows = report(root)
    control = next(
        r for r in rows if r["band_index"] == 1 and r["window"] == "100-350 BP"
    )
    assert control["grid_ids"] == ["1030", "1031", "927", "929", "980"]
    assert control["ratio_of_weighted_covers_percent"] == pytest.approx(
        16.8673, abs=0.0001
    )
    assert control["weighted_mean_cell_ratio_percent"] == pytest.approx(
        15.8082, abs=0.0001
    )
    assert control["excluded_area_km2"] > 0
    assert all(
        r["ratio_of_weighted_covers_percent"] is None
        for r in rows
        if r["band_index"] == 3
    )


def test_methods_table_matches_regenerated_source() -> None:
    import os
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.cereal_share import report

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    page = (
        Path(__file__).resolve().parents[5]
        / "reports/science/swedish-landscape-history/methods.md"
    )
    content = page.read_text()
    rows = report(root)
    assert len(rows) == 40
    for row in rows:

        def fmt(value: float | None) -> str:
            return "—" if value is None else f"{value:.4f}"

        latitude = 55 + 3 * row["band_index"]
        count = (
            len(row["grid_ids"])
            if row["zero_denominator_area_km2"] == 0
            else "see JSON"
        )
        expected = (
            f"| {latitude}–{latitude + 3}°N | {row['window']} | {count} | "
            f"{fmt(row['ratio_of_weighted_covers_percent'])} | "
            f"{fmt(row['weighted_mean_cell_ratio_percent'])} | "
            f"{row['excluded_area_km2']:.1f} | {row['zero_denominator_area_km2']:.1f} |"
        )
        assert expected in content


def test_noneditable_import_matches_checkout_or_refuses_changed_source(
    tmp_path: Path,
) -> None:
    import importlib.util
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim import cereal_share

    root = Path(__file__).resolve().parents[5]
    source = Path(cereal_share.__file__)
    installed = tmp_path / "cereal_share.py"
    installed.write_bytes(source.read_bytes())

    def load() -> ModuleType:
        spec = importlib.util.spec_from_file_location(
            "bijux_pollenomics_dev.landscape_history.landclim.installed_cereal_share",
            installed,
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    assert load().calculation_pins(root)
    installed.write_bytes(
        source.read_bytes() + b"\n# changed installed implementation\n"
    )
    with pytest.raises(ValueError, match="Calculation source differs"):
        load().calculation_pins(root)


def test_report_refuses_different_imported_dependency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import (
        aggregation,
        cereal_share,
    )

    source = tmp_path / "aggregation.py"
    source.write_bytes(
        Path(aggregation.__file__).read_bytes()
        + b"\n# different installed implementation\n"
    )
    monkeypatch.setattr(aggregation, "__file__", str(source))
    with pytest.raises(ValueError, match="Calculation source differs"):
        cereal_share.report(Path(__file__).resolve().parents[5])
