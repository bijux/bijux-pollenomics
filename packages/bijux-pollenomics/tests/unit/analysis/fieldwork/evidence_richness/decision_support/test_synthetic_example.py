"""The reproducible example stays synthetic and does not impute missing evidence."""

import csv
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.decision_support.synthetic_example import (
    write_example,
)


def test_synthetic_figure_and_tables_preserve_missing_and_ties(tmp_path: Path) -> None:
    output = tmp_path / "example"
    write_example(output)
    with (output / "comparison.csv").open(encoding="utf-8", newline="") as stream:
        rows = {row["candidate"]: row for row in csv.DictReader(stream)}
    assert rows["synthetic-a"]["synthetic-c"] == "dominates"
    assert rows["synthetic-a"]["synthetic-b"] == "incomparable"
    assert rows["synthetic-a"]["synthetic-e"] == "tied"
    assert rows["synthetic-a"]["synthetic-d"] == "unknown"
    with (output / "utility.csv").open(encoding="utf-8", newline="") as stream:
        utility = {row["candidate"]: row for row in csv.DictReader(stream)}
    assert utility["synthetic-d"]["equal"] == "unavailable"
    assert utility["synthetic-a"]["chronology-weighted"] == "2"
    assert utility["synthetic-b"]["proxy-weighted"] == "2"
    svg = ET.parse(output / "comparison.svg").getroot()
    assert (
        len(
            svg.findall(
                "{http://www.w3.org/2000/svg}g/{http://www.w3.org/2000/svg}circle"
            )
        )
        == 3
    )
    assert "synthetic-d: chronology unknown" in "".join(svg.itertext())
    with pytest.raises(FileExistsError):
        write_example(output)
