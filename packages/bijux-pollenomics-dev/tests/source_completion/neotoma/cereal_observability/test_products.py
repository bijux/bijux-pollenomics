"""Figures preserve state distinctions and keep numerical effort hypothetical."""

from __future__ import annotations

import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.inventory import (
    build_inventory,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.products import (
    effort_controls,
    effort_curves,
    effort_rows,
    parquet_bytes,
    status_raster,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.summaries import (
    summarize,
)

from .test_inventory import fixture


@pytest.fixture(autouse=True)
def plot_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "artifacts/plot-cache"
    cache.mkdir(parents=True)
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache))


def test_zero_and_unknown_have_different_actual_svg_marks() -> None:
    counts, vocabulary = fixture()
    counts["observations"][0].update(exact_numeric_value="0", exact_integer="0")
    inventory = build_inventory(counts, vocabulary)
    root = ET.fromstring(
        status_raster(summarize(inventory, {}), {"scope": "synthetic"})
    )
    assert root.attrib["width"] == "1520"
    assert int(root.attrib["height"]) == 228
    ns = {"s": "http://www.w3.org/2000/svg"}
    zero = root.find("s:g[@data-reporting-status='recorded_zero']", ns)
    unknown = root.find("s:g[@data-reporting-status='unreported']", ns)
    assert zero is not None and unknown is not None
    assert zero.find("s:circle", ns) is not None and zero.find("s:path", ns) is None
    assert (
        unknown.find("s:path", ns) is not None and unknown.find("s:circle", ns) is None
    )
    assert int(zero.attrib["data-query-slots"]) == 1
    assert int(unknown.attrib["data-query-slots"]) == 7
    assert "not identified cereals" in (root.findtext("s:desc", namespaces=ns) or "")


def test_effort_controls_are_separate_from_actual_unavailable_denominators() -> None:
    counts, vocabulary = fixture()
    inventory = build_inventory(counts, vocabulary)
    actual = effort_rows(inventory)
    assert len(actual) == 2
    assert all(
        row["independent_trials"] is None and row["detection_probability"] is None
        for row in actual
    )
    control = effort_controls()
    p1 = [row for row in control if row["target_proportion"] == 0.01]
    assert p1[0]["detection_probability"] == pytest.approx(1 - 0.99**100)
    assert p1[1]["detection_probability"] > p1[0]["detection_probability"]
    assert p1[1]["common_effort_probability"] == p1[0]["common_effort_probability"]
    pytest.importorskip("altair")
    first = effort_curves({"scope": "synthetic"})
    assert first == effort_curves({"scope": "synthetic"})
    root = ET.fromstring(first)
    encoded = root.findtext("{http://www.w3.org/2000/svg}metadata")
    assert encoded is not None
    values = json.loads(encoded)["synthetic_vegalite_spec"]["data"]["values"]
    assert len(values) == 3000
    assert {row["assumed_proportion"] for row in values} == {"0.001", "0.01", "0.05"}
    assert all(row["scope"].startswith("synthetic") for row in control)


def test_parquet_keeps_null_and_exact_source_strings() -> None:
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    counts, vocabulary = fixture()
    inventory = build_inventory(counts, vocabulary)
    raw = parquet_bytes(inventory["rows"], {"source_revision": "synthetic"})
    table = pq.read_table(pa.BufferReader(raw))
    assert table.to_pylist() == inventory["rows"]
    assert (
        json.loads(table.schema.metadata[b"bijux.cereal_observability"])[
            "source_revision"
        ]
        == "synthetic"
    )
    assert table.column("independent_trials").null_count == 8
