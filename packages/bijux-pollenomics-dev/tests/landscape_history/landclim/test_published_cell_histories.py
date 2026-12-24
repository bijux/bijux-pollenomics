"""Check full source-keyed histories and refusal semantics."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.published_cell_histories import (
    histories,
)


def test_all_source_windows_and_missing_status() -> None:
    """Every source slot survives, while invalid or missing estimates stay blank."""
    root = Path(__file__).resolve().parents[5]
    result = histories(root)
    assert result["counts"] == {"eligible": 567, "no_data": 82, "invalid": 1}
    assert len(result["histories"]) == 26
    assert all(len(rows) == 25 for rows in result["histories"].values())
    for rows in result["histories"].values():
        for row in rows:
            assert "!row=" in row["mean_source_locator"]
            assert "!row=" in row["standard_error_source_locator"]
            if row["status"] != "eligible":
                assert all(
                    row[metric] is None
                    for metric in (
                        "source_OL",
                        "source_AL",
                        "source_Secale",
                        "source_Cerealia_t",
                    )
                )
    invalid = next(
        row for row in result["histories"]["1336"] if row["younger_bp"] == 350
    )
    assert invalid["older_bp"] == 700 and invalid["status"] == "invalid"
    rows = result["histories"]["932"]
    assert rows[0]["status"] == "no_data" and rows[0]["source_OL"] is None
    assert sum(row["status"] == "eligible" for row in rows) == 24
    # Conditional catalogue-label screen; this does not establish KK10 rasters.
    whole = [
        (row["younger_bp"], row["older_bp"])
        for row in rows
        if row["status"] == "eligible"
        and row["younger_bp"] >= 100
        and row["older_bp"] <= 7700
    ]
    expected = [
        (100, 350),
        (350, 700),
        *((year, year + 500) for year in range(700, 7700, 500)),
    ]
    assert whole == expected and len(whole) == 16
    assert next(row for row in rows if row["younger_bp"] == 7700)["older_bp"] == 8200
    assert result["histories"]["1285"][0]["status"] == "no_data"
    for grid in ("932", "1285"):
        assert result["recent_change_pp"][grid] == {
            "source_OL": None,
            "source_AL": None,
        }


def test_refuses_foreign_checkout(tmp_path: Path) -> None:
    """Do not combine one checkout's loaded owners with another's source data."""
    with pytest.raises(ValueError, match="outside requested checkout"):
        histories(tmp_path)


def test_detects_source_fixture_mutation_after_loading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A changed source fixture is refused at the post-calculation check."""
    from typing import Any

    from bijux_pollenomics_dev.landscape_history.landclim import (
        published_cell_histories as module,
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
        module.histories(root)


def test_grid_932_raw_source_has_one_missing_and_24_older_windows() -> None:
    """Check the full native window roster rather than inferring a 16-window subset."""
    from collections import Counter
    import csv
    from io import TextIOWrapper
    from zipfile import ZipFile

    from bijux_pollenomics.collection.sources.landclim.quality import (
        landclim_ii_quality_lookup,
    )

    root = Path(__file__).resolve().parents[5]
    quality = landclim_ii_quality_lookup(
        root / "data/landclim/raw/landclim_ii_grid_cell_quality.xlsx"
    )["932"]
    assert Counter(quality.values()) == {"low": 24, "no_pollen_data": 1}
    assert [
        window for window, value in quality.items() if value == "no_pollen_data"
    ] == ["0-100 BP"]
    with ZipFile(root / "data/landclim/raw/landclim_ii_reveals_results.zip") as archive:
        means = [
            name
            for name in archive.namelist()
            if name.startswith("LANDCLIMII.RV.means.JUN2021/TW")
            and name.endswith(".csv")
        ]
        assert len(means) == 25
        for name in means:
            with archive.open(name) as raw:
                rows = csv.DictReader(TextIOWrapper(raw, encoding="utf-8-sig"))
                assert sum(row["LCGRID_ID"] == "932" for row in rows) == 1
