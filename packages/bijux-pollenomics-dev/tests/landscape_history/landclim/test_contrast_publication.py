"""Publication replay, missingness and source-identity controls."""

from collections.abc import Iterator
import csv
import json
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics_dev.landscape_history.landclim import contrast_publication
from bijux_pollenomics_dev.landscape_history.landclim.inputs import SOURCE


@pytest.fixture
def local_scratch() -> Iterator[Path]:
    """Keep publication scratch within its source repository."""
    artifacts = Path(__file__).resolve().parents[5] / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="contrast-publication-", dir=artifacts
    ) as name:
        yield Path(name)


def test_retained_publication_replays_from_source(local_scratch: Path) -> None:
    pytest.importorskip("pygal")
    root = Path(__file__).resolve().parents[5]
    destination = local_scratch / "report"
    contrast_publication.publish(root, destination)
    with (destination / "contrast-calendar.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert sum(row["row_type"] == "adjacent" for row in rows) == 1248
    missing = next(
        row
        for row in rows
        if row["row_type"] == "adjacent"
        and row["grid_id"] == "932"
        and row["metric"] == "source_OL"
        and row["younger_start_bp"] == "0"
    )
    assert missing["direction"] == "unavailable" and missing["change_pp"] == ""
    assert any(
        row["row_type"] == "terminal_calendar" and row["status"] == "unavailable"
        for row in rows
    )
    assert any(
        row["row_type"] == "raw_0_100" and row["status"] == "not_equated"
        for row in rows
    )
    receipt = json.loads((destination / "receipt.json").read_bytes())
    assert receipt["source_revision"]["kind"] == "git_blob"
    svg = ET.parse(destination / "transition-matrix.svg").getroot()
    assert svg.get("role") == "img" and not any(
        element.tag.endswith("script") for element in svg.iter()
    )
    assert "circle" in " ".join(svg.itertext()) and "cross" in " ".join(svg.itertext())
    contrast_publication.verify_published(destination)
    for name in ("contrast-calendar.csv", "transition-matrix.svg", "receipt.json"):
        expected = (
            root / "reports/science/swedish-landscape-history/contrast-calendar" / name
        )
        assert (destination / name).read_bytes() == expected.read_bytes()
    with (destination / "contrast-calendar.csv").open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(ValueError, match="differs from receipt"):
        contrast_publication.verify_published(destination)


def test_changed_working_source_does_not_match_git_blob(tmp_path: Path) -> None:
    root = tmp_path / "repository"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    source = root / SOURCE
    source.parent.mkdir(parents=True)
    source.write_text('{"features": []}\n', encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", str(source)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "commit",
            "-qm",
            "record source",
        ],
        check=True,
    )
    assert contrast_publication._source_blob(root)
    source.write_text('{"features": [1]}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Working source bytes differ"):
        contrast_publication._source_blob(root)
