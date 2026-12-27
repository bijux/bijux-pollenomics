"""Check release artifacts against the represented cohort receipt."""

from collections.abc import Iterator
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.represented_publication import (
    publish,
    verify_publication,
)

from .classification_receipt import assert_current_classification_receipt


@pytest.fixture
def output_root() -> Iterator[Path]:
    """Keep generated test results in the active checkout artifacts directory."""
    root = Path(__file__).resolve().parents[5]
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory(
        prefix="represented-publication-", dir=artifacts
    ) as directory:
        yield Path(directory)


def test_publication_reopens_exact_results(output_root: Path) -> None:
    """The figure, receipt and CSV describe the same source-bound cohorts."""
    root = Path(__file__).resolve().parents[5]
    destination = output_root / "publication"
    publish(root, destination)
    assert not (destination / "INCOMPLETE").exists()
    retained = root / "reports/science/swedish-landscape-history/represented-cells"
    assert_current_classification_receipt(
        destination / "receipt.json",
        retained / "receipt.json",
        root,
        owner_fields=("direct_owner_sha256",),
    )
    with pytest.raises(ValueError, match="receipt.json"):
        verify_publication(root, destination)
    # Exercise the issued-byte reader with issued provenance, not fresh owner claims.
    (destination / "receipt.json").write_bytes((retained / "receipt.json").read_bytes())
    verify_publication(root, destination)
    receipt = json.loads((destination / "receipt.json").read_text())
    with (destination / "represented-change.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 6
    for row in rows:
        actual = receipt["cohorts"][row["cohort"]]
        metric = actual["metrics"][row["metric"]]
        assert float(row["change_percentage_points"]) == metric["change_pp"]
        assert json.loads(row["cell_weights_km2"]).keys() == set(actual["grid_ids"])
        assert row["older_weighted_numerator"] == metric["older_numerator"]
    with (destination / "cell-support.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        support = list(csv.DictReader(stream))
    unavailable = [
        row
        for row in support
        if row["grid_id"] == "1285"
        and row["younger_bp"] == "0"
        and row["older_bp"] == "100"
    ]
    assert len(unavailable) == 1 and unavailable[0]["status"] == "no_data"
    assert unavailable[0]["source_OL"] == unavailable[0]["source_AL"] == ""
    svg = ET.parse(destination / "cohort-comparison.svg").getroot()
    assert len(svg.findall("{http://www.w3.org/2000/svg}rect")) == 6
    (destination / "represented-change.csv").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="Published output differs"):
        verify_publication(root, destination)
    with pytest.raises(FileExistsError):
        publish(root, destination)
    assert (destination / "receipt.json").exists()


def test_handled_failure_removes_owned_partial_directory(
    output_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed write does not leave a partial destination for normal readers."""
    from typing import Any

    from bijux_pollenomics_dev.landscape_history.landclim import (
        represented_publication as module,
    )

    root = Path(__file__).resolve().parents[5]
    destination = output_root / "failed-publication"
    monkeypatch.setattr(module, "represented_comparison", lambda _root: {})

    def fail(path: Path, _result: dict[str, Any]) -> None:
        (path / "receipt.json").write_text("partial", encoding="utf-8")
        raise OSError("controlled failure")

    monkeypatch.setattr(module, "_write_publication", fail)
    with pytest.raises(OSError, match="controlled failure"):
        publish(root, destination)
    assert not destination.exists()
