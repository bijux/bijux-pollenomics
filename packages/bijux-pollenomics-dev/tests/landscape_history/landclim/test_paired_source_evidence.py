"""Exercise the source-to-reader evidence for the southern matched cells."""

from __future__ import annotations

import csv
import importlib.util
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.fixture
def repository() -> Path:
    return Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )


def test_source_evidence_is_available_to_the_reader() -> None:
    name = "bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence"
    assert importlib.util.find_spec(name) is not None


def test_native_rows_reconcile_to_the_matched_diagnostic(repository: Path) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence import (
        build_evidence,
    )

    result = build_evidence(repository)
    assert len(result.rows) == 16
    assert {row.grid_id for row in result.rows} == {
        "779",
        "829",
        "830",
        "831",
        "832",
        "878",
        "880",
        "882",
    }
    assert all(row.quality == "high" for row in result.rows)
    assert result.changes == pytest.approx(
        {
            "OL": -11.315657021294,
            "AL": -3.117853121135,
            "Secale": -3.020270090483,
            "Cerealia.t": -0.097583030652,
        },
        abs=1e-10,
    )
    selected = next(
        row
        for row in result.rows
        if row.grid_id == "829" and row.window == "100-350 BP"
    )
    assert selected.mean_locator.endswith("TW2.RV.estimates.jun21.csv!row=239")
    assert selected.values["Secale"] == "20.8199368534988"
    assert selected.values["Cerealia.t"] == "1.31926132515118"


def test_changed_source_identity_is_refused(
    monkeypatch: pytest.MonkeyPatch, repository: Path
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import (
        paired_source_evidence as evidence,
    )

    monkeypatch.setitem(evidence.SOURCE_HASHES, evidence.ARCHIVE, "0" * 64)
    with pytest.raises(ValueError, match="source identity changed"):
        evidence.build_evidence(repository)


def test_swapped_cereal_components_are_refused_even_when_total_is_unchanged(
    repository: Path,
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import (
        paired_source_evidence as evidence,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells

    cell = next(
        c
        for c in load_cells(repository)
        if c.grid_id == "829" and c.younger_bp == 100 and c.older_bp == 350
    )
    row = {name: str(cell.estimates[name]) for name in evidence.VARIABLES}
    row.update(lonDD=str(cell.longitude), latDD=str(cell.latitude))
    row["Secale"], row["Cerealia.t"] = row["Cerealia.t"], row["Secale"]
    with pytest.raises(ValueError, match="Native Secale differs"):
        evidence._reconcile_source(row, cell, errors=False)


def test_rendered_table_matches_the_source_reader(repository: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence",
            "--repository",
            str(repository),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    checkout = Path(__file__).resolve().parents[5]
    table = (
        checkout / "reports/science/swedish-landscape-history/paired-source-cells.csv"
    )
    assert result.stdout == table.read_text()
    rows = list(csv.DictReader(StringIO(result.stdout)))
    assert len(rows) == 16
    assert {row["window_bp1950"] for row in rows} == {"100-350 BP", "0-100 BP"}
