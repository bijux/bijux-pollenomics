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
