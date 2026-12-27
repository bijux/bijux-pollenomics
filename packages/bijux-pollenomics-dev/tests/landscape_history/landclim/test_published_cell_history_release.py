"""Verify actual generated per-cell tables and figures."""

from collections.abc import Iterator
import csv
from io import TextIOWrapper
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.published_cell_history_release import (
    publish,
    verify_release,
)

from .classification_receipt import assert_current_classification_receipt


@pytest.fixture
def output_root() -> Iterator[Path]:
    """Put generated release files under the current checkout's artifacts."""
    root = Path(__file__).resolve().parents[5]
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="cell-histories-", dir=artifacts) as directory:
        yield Path(directory)


def test_actual_cell_outputs_retain_every_window(output_root: Path) -> None:
    """Reopen all 26 tables and check gaps and paired-delta refusals."""
    root = Path(__file__).resolve().parents[5]
    destination = output_root / "release"
    publish(root, destination)
    receipt = json.loads((destination / "receipt.json").read_text())
    assert receipt["counts"] == {"eligible": 567, "no_data": 82, "invalid": 1}
    directories = sorted((destination / "cells").iterdir())
    assert len(directories) == 26
    statuses: dict[str, int] = {}
    for directory in directories:
        with (directory / "history.csv").open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == 25
        for row in rows:
            assert (root / row["raw_archive_source"]).is_file()
            statuses[row["status"]] = statuses.get(row["status"], 0) + 1
            if row["status"] != "eligible":
                assert all(
                    row[key] == ""
                    for key in (
                        "source_OL",
                        "source_AL",
                        "source_Secale",
                        "source_Cerealia_t",
                    )
                )
        svg = ET.parse(directory / "history.svg").getroot()
        assert svg.tag == "{http://www.w3.org/2000/svg}svg"
        if directory.name in ("932", "1285"):
            assert (
                rows[0]["recent_OL_change_pp"] == rows[0]["recent_AL_change_pp"] == ""
            )
        if directory.name == "1336":
            row = next(row for row in rows if row["younger_bp"] == "350")
            assert row["status"] == "invalid" and row["source_OL"] == ""
    assert statuses == receipt["counts"]
    retained = root / "reports/science/swedish-landscape-history/cell-histories"
    assert_current_classification_receipt(
        destination / "receipt.json",
        retained / "receipt.json",
        root,
        owner_fields=("direct_owner_sha256",),
    )
    with pytest.raises(ValueError, match="receipt.json"):
        verify_release(root, destination)
    # Keep historical provenance exact while exercising every issued member check.
    (destination / "receipt.json").write_bytes((retained / "receipt.json").read_bytes())
    verify_release(root, destination)
    with (
        root / "reports/science/swedish-landscape-history/cell-dispositions.csv"
    ).open(newline="", encoding="utf-8") as stream:
        source = next(
            row
            for row in csv.DictReader(stream)
            if row["grid_id"] == "829"
            and row["younger_bp"] == "100"
            and row["older_bp"] == "350"
        )
    with (destination / "cells/829/history.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        published = next(
            row
            for row in csv.DictReader(stream)
            if row["younger_bp"] == "100" and row["older_bp"] == "350"
        )
    assert float(published["source_OL"]) == pytest.approx(float(source["source_OL"]))
    assert float(published["source_AL"]) == pytest.approx(float(source["source_AL"]))
    csv_path = destination / "cells/829/history.csv"
    original_bytes = csv_path.read_bytes()
    csv_path.write_bytes(original_bytes + b"altered")
    with pytest.raises(ValueError, match="Retained history differs"):
        verify_release(root, destination)
    csv_path.write_bytes(original_bytes)
    with pytest.raises(FileExistsError):
        publish(root, destination)


def test_blank_slot_splits_figure_line() -> None:
    """A missing window does not create a segment through an invented zero."""
    from bijux_pollenomics_dev.landscape_history.landclim.published_cell_history_release import (
        _figure,
    )

    rows: list[dict[str, Any]] = [
        {"younger_bp": 0, "older_bp": 100, "source_OL": 30.0, "source_AL": 4.0},
        {"younger_bp": 100, "older_bp": 350, "source_OL": None, "source_AL": None},
        {"younger_bp": 350, "older_bp": 700, "source_OL": 10.0, "source_AL": 2.0},
    ]
    root = _figure("1", rows).getroot()
    assert root is not None
    polylines = root.findall("polyline")
    assert len(polylines) == 4
    assert all(" " not in line.attrib["points"] for line in polylines)
    assert [line.attrib.get("stroke-dasharray") for line in polylines] == [
        None,
        None,
        "6 4",
        "6 4",
    ]
    assert len(root.findall("circle")) == len(root.findall("rect")) == 2
    assert "solid line and circles" in root.attrib["aria-label"]
    assert "dashed line and squares" in root.attrib["aria-label"]


def test_displayed_cell_values_match_original_archive() -> None:
    """Reconcile displayed values against native rows independently of the producer."""
    root = Path(__file__).resolve().parents[5]
    archive = root / "data/landclim/raw/landclim_ii_reveals_results.zip"
    member = "LANDCLIMII.RV.means.JUN2021/TW2.RV.estimates.jun21.csv"
    with ZipFile(archive) as source, source.open(member) as raw:
        rows = list(csv.DictReader(TextIOWrapper(raw, encoding="utf-8-sig")))
    matches = [row for row in rows if row["LCGRID_ID"] == "829"]
    assert len(matches) == 1
    history = (
        root
        / "reports/science/swedish-landscape-history/cell-histories/cells/829/history.csv"
    )
    with history.open(newline="", encoding="utf-8") as stream:
        windows = [
            row
            for row in csv.DictReader(stream)
            if row["younger_bp"] == "100" and row["older_bp"] == "350"
        ]
    assert len(windows) == 1
    assert windows[0]["status"] == "eligible"
    assert windows[0]["source_OL"] == matches[0]["OL"]
    assert windows[0]["source_AL"] == matches[0]["AL"]


def test_handled_failure_removes_own_partial_release(
    output_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed write removes its own incomplete files without touching existing paths."""
    from bijux_pollenomics_dev.landscape_history.landclim import (
        published_cell_history_release as module,
    )

    root = Path(__file__).resolve().parents[5]
    destination = output_root / "failed-release"
    monkeypatch.setattr(
        module,
        "histories",
        lambda _root: {
            "histories": {"1": []},
            "recent_change_pp": {"1": {"source_OL": None, "source_AL": None}},
        },
    )

    def fail(_grid: str, _rows: list[dict[str, Any]]) -> ET.ElementTree:
        raise OSError("controlled figure failure")

    monkeypatch.setattr(module, "_figure", fail)
    with pytest.raises(OSError, match="controlled figure failure"):
        publish(root, destination)
    assert not destination.exists()


def test_all_missing_figure_has_no_data_marks() -> None:
    """An unavailable history remains a blank chart rather than zero evidence."""
    from bijux_pollenomics_dev.landscape_history.landclim.published_cell_history_release import (
        _figure,
    )

    svg = _figure(
        "1", [{"younger_bp": 0, "older_bp": 100, "source_OL": None, "source_AL": None}]
    ).getroot()
    assert svg is not None
    assert not svg.findall("polyline") and not svg.findall("circle")
    assert not svg.findall("rect")


def test_noncanonical_grid_is_refused_before_creating_output(
    output_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unsafe or ambiguous grid names cannot become filesystem paths."""
    from bijux_pollenomics_dev.landscape_history.landclim import (
        published_cell_history_release as module,
    )

    root = Path(__file__).resolve().parents[5]
    destination = output_root / "invalid-release"
    monkeypatch.setattr(
        module, "histories", lambda _root: {"histories": {"../escape": []}}
    )
    with pytest.raises(ValueError, match="canonical decimal"):
        publish(root, destination)
    assert not destination.exists()
