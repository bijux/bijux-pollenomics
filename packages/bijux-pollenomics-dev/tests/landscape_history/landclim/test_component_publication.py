"""Publication and interruption controls for modeled component comparisons."""

import csv
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics_dev.landscape_history.landclim import component_publication
from bijux_pollenomics_dev.landscape_history.landclim.inputs import SOURCE

from .classification_receipt import assert_current_classification_receipt


def test_publication_reconciles_table_figure_and_source(tmp_path: Path) -> None:
    pytest.importorskip("pygal")
    root = Path(__file__).resolve().parents[5]
    destination = tmp_path / "component-report"
    component_publication.publish(root, destination)
    with (destination / "component-change.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        rows = list(csv.DictReader(stream))
    southern = next(
        r
        for r in rows
        if r["cohort"] == "fixed_recent"
        and r["comparison"] == "full"
        and r["south_latitude"] == "55"
    )
    assert float(southern["al_change_pp"]) == pytest.approx(-3.117853121134901)
    missing = next(
        r
        for r in rows
        if r["cohort"] == "fixed_recent"
        and r["comparison"] == "full"
        and r["south_latitude"] == "64"
    )
    assert missing["status"] == "unavailable" and missing["ol_change_pp"] == ""
    receipt = json.loads((destination / "receipt.json").read_bytes())
    assert receipt["plotting_library"]["name"] == "pygal"
    assert receipt["source_revision"]["kind"] == "git_blob"
    svg = ET.parse(destination / "diverging-bars.svg").getroot()
    assert svg.get("role") == "img"
    assert "64 to 67 degrees north" in " ".join(svg.itertext())
    assert any(element.get("id") == "component-hatch" for element in svg.iter())
    assert not any(element.tag.endswith("script") for element in svg.iter())
    component_publication.verify_published(destination)
    for name in ("component-change.csv", "diverging-bars.svg", "receipt.json"):
        published = (
            root / "reports/science/swedish-landscape-history/component-change" / name
        )
        if name == "receipt.json":
            assert_current_classification_receipt(destination / name, published, root)
        else:
            assert (destination / name).read_bytes() == published.read_bytes()
    current_receipt = destination / "receipt.json"
    retained_receipt = (
        root / "reports/science/swedish-landscape-history/component-change/receipt.json"
    )
    original = current_receipt.read_bytes()
    for owner in ("classification", "aggregation"):
        altered = json.loads(original)
        altered["represented_owner_sha256"][owner] = "0" * 64
        try:
            current_receipt.write_text(json.dumps(altered))
            with pytest.raises(AssertionError):
                assert_current_classification_receipt(
                    current_receipt, retained_receipt, root
                )
        finally:
            current_receipt.write_bytes(original)
    altered = json.loads(original)
    assert type(altered["windows_bp"]["younger"][0]) is int
    altered["windows_bp"]["younger"][0] = False
    try:
        current_receipt.write_text(json.dumps(altered))
        with pytest.raises(AssertionError):
            assert_current_classification_receipt(
                current_receipt, retained_receipt, root
            )
    finally:
        current_receipt.write_bytes(original)
    with (destination / "component-change.csv").open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(ValueError, match="differs from its receipt"):
        component_publication.verify_published(destination)


def test_source_revision_refuses_different_working_bytes(tmp_path: Path) -> None:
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
    assert component_publication._source_revision(root)
    source.write_text('{"features": [1]}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Working source bytes differ"):
        component_publication._source_revision(root)


def test_interrupted_render_removes_only_its_owned_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[5]
    destination = tmp_path / "failed-report"
    monkeypatch.setattr(
        component_publication,
        "source_components",
        lambda _root: {
            "rows": [],
            "individual_cells": [],
            "southern_fixed_recent_leave_one_out": [],
        },
    )

    def fail(_root: Path, _figure: Path, _rows: list[dict[str, object]]) -> str:
        raise RuntimeError("render failed")

    monkeypatch.setattr(component_publication, "_plot", fail)
    with pytest.raises(RuntimeError, match="render failed"):
        component_publication.publish(root, destination)
    assert not destination.exists()
