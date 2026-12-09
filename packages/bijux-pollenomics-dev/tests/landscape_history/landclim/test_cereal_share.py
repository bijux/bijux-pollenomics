"""Check cereal fractions on identical positive-open-land support."""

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


@pytest.mark.parametrize(
    "row", [(1, 0, 1), (1, -1, 0), (1, 1, 2), (0, 1, 1), (1, float("nan"), 0)]
)
def test_invalid_cover_or_weight_is_refused(row: tuple[float, float, float]) -> None:
    with pytest.raises(ValueError):
        summarize([row])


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
