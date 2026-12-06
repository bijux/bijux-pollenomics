"""Exercise the source-to-reader evidence for the southern matched cells."""

from __future__ import annotations

import csv
import importlib.util
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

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


def test_median_cell_changes_keep_the_exact_matched_source_cohort(
    repository: Path,
) -> None:
    from dataclasses import replace

    from bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence import (
        build_evidence,
        median_cell_changes,
    )

    evidence = build_evidence(repository)
    result = median_cell_changes(evidence)
    assert result["grid_ids"] == [
        "779",
        "829",
        "830",
        "831",
        "832",
        "878",
        "880",
        "882",
    ]
    assert {
        key: float(value) for key, value in result["median_change_pp"].items()
    } == pytest.approx(
        {
            "OL": -11.36325759874115,
            "AL": -1.299657836898795,
            "Secale": -0.7490571579994035,
            "Cerealia.t": 0.1057537625783755,
        },
        abs=1e-12,
    )
    assert result["weighted_mean_change_pp"] == pytest.approx(
        evidence.changes, abs=1e-12
    )
    assert (
        float(result["median_change_pp"]["Cerealia.t"])
        > 0
        > evidence.changes["Cerealia.t"]
    )
    with pytest.raises(ValueError, match="matched source cohort"):
        median_cell_changes(replace(evidence, rows=evidence.rows[:-1]))
    with pytest.raises(ValueError, match="matched source cohort"):
        median_cell_changes(
            replace(evidence, rows=evidence.rows[:-1] + (evidence.rows[0],))
        )
    with pytest.raises(ValueError, match="matched source cohort"):
        median_cell_changes(
            replace(
                evidence,
                rows=(replace(evidence.rows[0], quality="low"), *evidence.rows[1:]),
            )
        )
    with pytest.raises(ValueError, match="weighted change differs"):
        median_cell_changes(replace(evidence, changes={**evidence.changes, "AL": 0.0}))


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


def test_opt_in_median_output_comes_from_the_same_source_reader(
    repository: Path,
) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence",
            "--repository",
            str(repository),
            "--median-cell-change",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    summary = json.loads(result.stdout)
    assert len(summary["grid_ids"]) == 8
    assert (
        summary["source_archive_sha256"]
        == "c585f0691ad95342b8aba083b90fe91dc398f985b6b7fbc19561299389c4fb86"
    )
    assert (
        summary["quality_workbook_sha256"]
        == "6b805ee27f07d3d047bb785ae5315388b1d3a4b123d510a27f77a86915bc7488"
    )
    assert float(summary["median_change_pp"]["Cerealia.t"]) == pytest.approx(
        0.1057537625783755, abs=1e-12
    )
    assert summary["weighted_mean_change_pp"]["Cerealia.t"] == pytest.approx(
        -0.097583030652, abs=1e-10
    )


def test_tree_proxy_and_native_pfts_keep_the_same_matched_cells(
    repository: Path,
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence import (
        build_evidence,
        tree_class_comparison,
    )

    result = tree_class_comparison(repository, build_evidence(repository))
    assert len(result["grid_ids"]) == 8
    assert len(result["source_rows"]) == 16
    assert result["source_rows"][0]["mean_locator"].endswith(
        "TW2.RV.estimates.jun21.csv!row=221"
    )
    assert result["source_rows"][0]["quality_locator"].startswith("GC_quality_by_TW!E")
    assert len(result["tree_taxa"]) == 14
    assert result["metrics"]["tree_assigned"]["change_pp"] == pytest.approx(
        12.600333177750265, abs=1e-10
    )
    assert result["metrics"]["ET"]["change_pp"] == pytest.approx(
        7.777695148708677, abs=1e-10
    )
    assert result["metrics"]["ST"]["change_pp"] == pytest.approx(
        3.5379618725856936, abs=1e-10
    )
    assert result["metrics"]["OL"]["change_pp"] == pytest.approx(
        -11.315657021294172, abs=1e-10
    )


@pytest.mark.parametrize("column", ["Picea", "ET", "ST"])
def test_tree_comparison_refuses_a_changed_native_taxon(
    monkeypatch: pytest.MonkeyPatch, repository: Path, column: str
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import (
        paired_source_evidence as evidence,
    )

    original = evidence._read_member

    def altered(archive: ZipFile, member: str) -> dict[str, tuple[int, dict[str, str]]]:
        result = original(archive, member)
        result["829"][1][column] = "0"
        return result

    monkeypatch.setattr(evidence, "_read_member", altered)
    with pytest.raises(ValueError, match="Native.*differs"):
        evidence.tree_class_comparison(repository, evidence.build_evidence(repository))


def test_opt_in_tree_comparison_uses_the_same_reader(repository: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence",
            "--repository",
            str(repository),
            "--tree-class-comparison",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    summary = json.loads(result.stdout)
    assert len(summary["source_rows"]) == 16
    assert summary["metrics"]["OL"]["change_pp"] == pytest.approx(
        -11.315657021294172, abs=1e-10
    )
    assert "not measured forest" in summary["scope"]
