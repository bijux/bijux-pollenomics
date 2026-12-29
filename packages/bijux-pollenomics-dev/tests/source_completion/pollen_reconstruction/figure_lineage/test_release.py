"""Exercise the lineage consumer against actual retained Swedish products."""

from __future__ import annotations

from collections.abc import Iterator
from copy import deepcopy
from fractions import Fraction
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.inputs.point_age_source import validate_point_source
from bijux_pollenomics_dev.source_completion.land_use.comparison import render_csv
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.figure_lineage import (
    release,
    reverse,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.figure_lineage.owners import (
    LAND_USE,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison.workflow import (
    REQUEST,
)

_REPOSITORY = Path(__file__).resolve().parents[6]


class _MarkIDs(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.outputs: set[str] = set()
        self.references: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if value is not None and tag == "output" and name == "id":
                self.outputs.add(value)
            if (
                value is not None
                and tag == "a"
                and name == "href"
                and value.startswith("#mark-")
            ):
                self.references.add(value[1:])


def _rows(bundle: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in (bundle / "lineage.jsonl").read_text().splitlines()
    ]


@pytest.fixture(scope="module")
def source_bundle() -> Iterator[Path]:
    """Publish the retained public evidence into a private, ignored test bundle."""
    artifacts = _REPOSITORY / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="figure-lineage-", dir=artifacts) as directory:
        output = Path(directory) / "bundle"
        release.publish(_REPOSITORY, output)
        yield output


def test_readback_binds_marks_units_and_unavailable_states(source_bundle: Path) -> None:
    manifest = release.verify(_REPOSITORY, source_bundle)
    raw = _rows(source_bundle)
    assert manifest["result_count"] == len(raw)
    assert len(raw) == len({row["result_id"] for row in raw})
    records = {row["result_id"]: row for row in raw}
    grid = records["landclim-ol-829"]
    assert Fraction(grid["value"]) == Fraction("12.7453730086143")
    assert grid["unit"] == "percentage_points"
    assert [row["window_bp1950"] for row in grid["lineage"]["source_cells"]] == [
        [100, 350],
        [350, 700],
    ]
    assert all("row=239" in row["locator"] for row in grid["lineage"]["source_cells"])
    observed = records["boke-54001-0-100-pollen-29"]
    assert (observed["value"], observed["unit"]) == ("355", "literal_nisp")
    assert sum(row["count"] for row in observed["lineage"]["sample_cells"]) == 355
    regional = records["boke-54001-0-100-reveals-29"]
    assert float(regional["value"]) == pytest.approx(78.47506222753152)
    assert regional["lineage"]["physical_sample_ids"] == [552391, 552390]
    assert regional["lineage"]["literal_full_pollen_nisp"] == 1070
    assert regional["unit"] == "percent_cover"
    for key in (
        "landclim-ol-1336-350-700",
        "landclim-kk10-hyde-match",
        "boke-54001-0-100-reveals-age-support",
        "boke-love-private-authority",
    ):
        assert records[key]["value"] is records[key]["mark_id"] is None
    recent = records["boke-54001-pollen-414-sample-552391"]
    older = records["boke-54001-pollen-414-sample-552400"]
    assert recent["value"] is recent["mark_id"] is None
    assert (
        recent["lineage"]["native_cell_status"]
        == "omitted_known_dataset_taxon_conditional_nondetection"
    )
    assert older["value"] == "1"
    assert older["lineage"]["selected_point_age_bp1950"] == 745.7
    assert older["lineage"]["dataset_reported_cells"] == 6
    view = _MarkIDs()
    view.feed((source_bundle / "trace-view.html").read_text())
    assert (
        view.outputs
        == view.references
        == {row["mark_id"] for row in raw if row["mark_id"]}
    )


def test_verifier_refuses_a_stale_figure_after_equal_total_grid_swap(
    source_bundle: Path, tmp_path: Path
) -> None:
    peers = tmp_path / "peers"
    shutil.copytree(_REPOSITORY / LAND_USE, peers)
    retained = json.loads((peers / "comparison.json").read_bytes())["pollen_only_pair"][
        "pairs"
    ]
    changed = deepcopy(retained)
    left, right = (
        next(row for row in changed if row["grid_id"] == grid)
        for grid in ("829", "830")
    )
    assert left["latitude"] == right["latitude"]
    for name in ("older_ol_percent", "younger_ol_percent", "change_pp"):
        left[name], right[name] = right[name], left[name]
    assert [(row["grid_id"], row["latitude"]) for row in changed] == [
        (row["grid_id"], row["latitude"]) for row in retained
    ]
    assert sum(Fraction(str(row["change_pp"])) for row in changed) == sum(
        Fraction(str(row["change_pp"])) for row in retained
    )
    (peers / "pollen-pairs.csv").write_text(render_csv(changed))
    with pytest.raises(ValueError, match="LandClim peer differs.*pollen-pairs.csv"):
        release.verify(_REPOSITORY, source_bundle, land_use_peers=peers)


def test_point_source_refuses_wrong_window_owner() -> None:
    request = json.loads((_REPOSITORY / REQUEST).read_bytes())
    pooled = request["regional"]["samples"][0]
    assert pooled["counts"] == [355, 9, 11]
    pooled["native_source"]["sample_ids"][0] = 552418
    with pytest.raises(LRARefusal, match="native point-window membership differs"):
        validate_point_source(request, _REPOSITORY)


def test_reverse_lookup_retains_refusals_and_unknown_sources(
    source_bundle: Path,
) -> None:
    index = json.loads((source_bundle / "reverse-index.json").read_text())
    selected = reverse.lookup(index, "neotoma:dataset:54001")
    assert selected["status"] == "selected_relations"
    relations = [row for entry in selected["matches"] for row in entry["results"]]
    present = next(
        row for row in relations if row["result_id"] == "boke-54001-0-100-pollen-29"
    )
    missing = next(
        row
        for row in relations
        if row["result_id"] == "boke-54001-pollen-414-sample-552391"
    )
    assert present["mark_id"] == "mark-boke-54001-0-100-pollen-29"
    assert missing["mark_id"] is None and missing["reason"]
    assert reverse.lookup(index, "neotoma:dataset:999999")["status"] == "unresolved"
    assert any(row["result_id"] == "landclim-ol-829" for row in index["unresolved"])
    view = (source_bundle / "trace-view.html").read_text()
    assert "retained_public_native_source" in view
    assert selected["matches"][0]["source"]["source_snapshot_sha256"] in view
    verified = release.lookup(_REPOSITORY, source_bundle, "neotoma:dataset:54001")
    assert verified["status"] == "selected_relations"
    assert any(row["result_id"] == present["result_id"] for row in verified["records"])


def test_reader_refuses_a_resealed_changed_source_version(
    source_bundle: Path, tmp_path: Path
) -> None:
    bundle = tmp_path / "stale-source"
    shutil.copytree(source_bundle, bundle)
    path = bundle / "reverse-index.json"
    index = json.loads(path.read_text())
    index["sources"][0]["source"]["source_snapshot_sha256"] = "0" * 64
    path.write_text(json.dumps(index))
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["products_sha256"]["reverse-index.json"] = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Figure lineage differs.*reverse-index.json"):
        release.verify(_REPOSITORY, bundle)
    with pytest.raises(ValueError, match="Figure lineage differs.*reverse-index.json"):
        release.lookup(_REPOSITORY, bundle, "neotoma:dataset:54001")


@pytest.mark.parametrize(
    "change", ["unknown_schema", "downgraded_schema", "missing_index"]
)
def test_reader_rejects_unknown_schema_or_incomplete_inventory(
    source_bundle: Path, tmp_path: Path, change: str
) -> None:
    bundle = tmp_path / change
    shutil.copytree(source_bundle, bundle)
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if change == "missing_index":
        (bundle / "reverse-index.json").unlink()
        del manifest["products_sha256"]["reverse-index.json"]
    else:
        manifest["schema"] = "swedish-figure-lineage." + (
            "v1" if change == "downgraded_schema" else "v999"
        )
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Figure lineage (bundle inventory|differs)"):
        release.verify(_REPOSITORY, bundle)


@pytest.mark.parametrize("mutation", ["owner", "layer", "unit"])
def test_verifier_refuses_resealed_trace(
    source_bundle: Path, tmp_path: Path, mutation: str
) -> None:
    """Semantic identity is checked even when an output checksum was replaced."""
    bundle = tmp_path / "reassigned"
    shutil.copytree(source_bundle, bundle)
    rows = _rows(bundle)
    row = next(
        item for item in rows if item["result_id"] == "boke-54001-0-100-reveals-29"
    )
    if mutation == "owner":
        row["lineage"]["physical_sample_ids"][0] = 552418
    elif mutation == "layer":
        row["layer"] = "native-pollen"
    else:
        row["unit"] = "literal_nisp"
    body = "".join(
        json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in rows
    ).encode()
    (bundle / "lineage.jsonl").write_bytes(body)
    manifest = json.loads((bundle / "manifest.json").read_bytes())
    manifest["products_sha256"]["lineage.jsonl"] = hashlib.sha256(body).hexdigest()
    (bundle / "manifest.json").write_text(json.dumps(manifest, sort_keys=True) + "\n")
    with pytest.raises(ValueError, match="Figure lineage differs.*lineage.jsonl"):
        release.verify(_REPOSITORY, bundle)
