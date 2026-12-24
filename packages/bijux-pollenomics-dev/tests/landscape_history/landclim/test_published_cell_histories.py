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
