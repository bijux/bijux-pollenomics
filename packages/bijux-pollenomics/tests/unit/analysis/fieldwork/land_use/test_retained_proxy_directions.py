"""Source-bound check of the retained southern Sweden proxy comparison."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
import csv
from decimal import Decimal, localcontext
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics.analysis.fieldwork.land_use.vegetation import (
    TREE_ASSIGNED_TAXA,
    vegetation_proxy_values,
)
from bijux_pollenomics.reporting.modeled_context.contracts import (
    PANGAEA_WINDOWS_PRESENT_TO_OLDEST,
)


def _repository_root() -> Path:
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "pyproject.toml").is_file() and (
            candidate / "packages/bijux-pollenomics/pyproject.toml"
        ).is_file():
            return candidate
    raise RuntimeError("bijux-pollenomics repository root could not be located")


REPOSITORY_ROOT = _repository_root()


def _read(path: Path, expected: str) -> Any:
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected
    return json.loads(raw)


@pytest.fixture(scope="module")
def retained() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    product = _read(
        REPOSITORY_ROOT
        / "docs/report/countries/sweden/sweden_land_use_synthesis_v66.json",
        "c9aa7a1a57aabd0673c4411677da29b8add4a8d604c5db30aab6003a2a4d0380",
    )
    source = _read(
        REPOSITORY_ROOT
        / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson",
        "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e",
    )
    features = [feature["properties"] for feature in source["features"]]
    lookup = {row["record_id"]: row for row in features}
    assert len(lookup) == len(features)
    return product["rows"], lookup


def _join(
    rows: list[dict[str, Any]], source: dict[str, dict[str, Any]]
) -> dict[tuple[str, int, int], tuple[float, float, str]]:
    result: dict[tuple[str, int, int], tuple[float, float, str]] = {}
    target_windows: set[tuple[str, str, int, int]] = set()
    for row in rows:
        cell = source[row["landclim_record_id"]]
        key = (row["landclim_grid_record_id"], row["time_start_bp"], row["time_end_bp"])
        target_key = (row["target_name"], *key)
        assert target_key not in target_windows
        target_windows.add(target_key)
        assert key == (
            cell["parent_grid_record_id"],
            cell["time_start_bp"],
            cell["time_end_bp"],
        )
        assert row["quality_class"] == cell["quality_class"] != "no_pollen_data"
        published, assigned = vegetation_proxy_values(
            cell["reconstruction_values"], available=True
        )
        assert published is not None and assigned is not None
        assert abs(row["forest_cover"] - published) <= 0.000001
        value = (published, assigned, cell["quality_class"])
        if key in result:
            assert result[key] == value
        result[key] = value
    expected = {
        (grid, younger, older)
        for grid in ("779", "829")
        for _, younger, older in PANGAEA_WINDOWS_PRESENT_TO_OLDEST
    }
    assert set(result) == expected
    return result


def _sign(value: float | None) -> str:
    if value is None:
        return "absent"
    return "positive" if value > 0 else "negative" if value < 0 else "tie"


def test_source_bound_distinct_grid_transitions_and_quality(
    retained: tuple[list[dict[str, Any]], dict[str, dict[str, Any]]],
) -> None:
    rows, source = retained
    assert len(rows) == 150
    joined = _join(rows, source)
    assert len(joined) == 50
    result: Counter[str] = Counter()
    for grid in ("779", "829"):
        cells = sorted(
            (
                (younger, value)
                for (cell_grid, younger, _), value in joined.items()
                if cell_grid == grid
            ),
            reverse=True,
        )
        for (_, before), (_, after) in zip(cells, cells[1:], strict=False):
            first, second = after[0] - before[0], after[1] - before[1]
            opposite = {_sign(first), _sign(second)} == {"positive", "negative"}
            result["pairs"] += 1
            result["opposite"] += opposite
            result[grid] += opposite
            if before[2] == after[2] == "high":
                result["high_pairs"] += 1
                result["high_opposite"] += opposite
    assert result == {
        "pairs": 48,
        "opposite": 17,
        "779": 10,
        "829": 7,
        "high_pairs": 45,
        "high_opposite": 15,
    }
    by_target: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_target.setdefault(row["target_name"], []).append(row)
    repeated_opposites = 0
    for target_rows in by_target.values():
        target_rows.sort(key=lambda row: row["time_start_bp"], reverse=True)
        for before_row, after_row in zip(target_rows, target_rows[1:], strict=False):
            old_values = joined[
                (
                    before_row["landclim_grid_record_id"],
                    before_row["time_start_bp"],
                    before_row["time_end_bp"],
                )
            ]
            new_values = joined[
                (
                    after_row["landclim_grid_record_id"],
                    after_row["time_start_bp"],
                    after_row["time_end_bp"],
                )
            ]
            repeated_opposites += {
                _sign(new_values[0] - old_values[0]),
                _sign(new_values[1] - old_values[1]),
            } == {"positive", "negative"}
    assert repeated_opposites == 57
    old = joined[("779", 10200, 10700)]
    new = joined[("779", 9700, 10200)]
    assert new[0] - old[0] == pytest.approx(21.577192391308905)
    assert new[1] - old[1] == pytest.approx(-16.627537854213955)


def test_join_refuses_missing_windows_and_inconsistent_repeated_targets(
    retained: tuple[list[dict[str, Any]], dict[str, dict[str, Any]]],
) -> None:
    rows, source = retained
    missing = [
        row for row in rows if row["landclim_record_id"] != "937075:779:10200-10700-bp"
    ]
    with pytest.raises(AssertionError):
        _join(missing, source)
    inconsistent = deepcopy(rows)
    inconsistent[0]["forest_cover"] += 1
    with pytest.raises(AssertionError):
        _join(inconsistent, source)
    with pytest.raises(AssertionError):
        _join([*rows, rows[0]], source)


def test_public_comparison_matches_the_joined_source_and_retained_values(
    retained: tuple[list[dict[str, Any]], dict[str, dict[str, Any]]],
) -> None:
    rows, source = retained
    joined = _join(rows, source)
    old = joined[("779", 10200, 10700)]
    new = joined[("779", 9700, 10200)]
    displayed = {}
    for row in rows:
        if row["landclim_grid_record_id"] == "779":
            displayed[row["time_start_bp"]] = row["forest_cover"]
    source_change = displayed[9700] - displayed[10200]
    tree_change = new[1] - old[1]
    page = (
        REPOSITORY_ROOT / "docs/public/nordic-atlas/southern-sweden-land-use/index.md"
    ).read_text(encoding="utf-8")
    assert f"increase by {source_change:.6f} percentage points" in page
    assert f"by approximately {abs(tree_change):.6f} points" in page
    assert "57 opposite target transitions" in page
    assert "must not be treated as 57 independent grid transitions" in page
    recent = [
        row
        for row in rows
        if row["target_name"] == "Finjasjön" and row["time_start_bp"] in (0, 100)
    ]
    assert len(recent) == 2
    for row in recent:
        value = joined[
            (row["landclim_grid_record_id"], row["time_start_bp"], row["time_end_bp"])
        ][1]
        assert f"{value:.3f}" in page


def test_sign_tie_and_absence_remain_distinct_from_display_rounding() -> None:
    assert _sign(0.0000004) == "positive"
    assert _sign(round(0.0000004, 6)) == "tie"
    assert _sign(None) == "absent"


def test_reassigning_a_shrub_changes_the_operational_direction() -> None:
    before = dict.fromkeys(TREE_ASSIGNED_TAXA, 0.0)
    before.update({"ET": 1.0, "ST": 0.0, "Pinus": 1.0, "Corylus.avellana": 0.0})
    after = dict.fromkeys(TREE_ASSIGNED_TAXA, 0.0)
    after.update({"ET": 2.0, "ST": 0.0, "Pinus": 0.5, "Corylus.avellana": 2.0})
    source_old, assigned_old = vegetation_proxy_values(before, available=True)
    source_new, assigned_new = vegetation_proxy_values(after, available=True)
    assert source_old is not None and source_new is not None
    assert assigned_old is not None and assigned_new is not None
    assert (_sign(source_new - source_old), _sign(assigned_new - assigned_old)) == (
        "positive",
        "negative",
    )
    after["Betula"] += after["Corylus.avellana"]
    after["Corylus.avellana"] = 0.0
    _, reassigned = vegetation_proxy_values(after, available=True)
    assert reassigned is not None and _sign(reassigned - assigned_old) == "positive"


def test_checked_retained_proxy_join_and_quality_counts(
    retained: tuple[list[dict[str, Any]], dict[str, dict[str, Any]]],
) -> None:
    checker = os.environ.get("BIJUX_LRA_SWEDISH_VEGETATION_CHECKER")
    if checker is None:
        pytest.skip("Compiled Swedish vegetation checker was not selected")
    assert TREE_ASSIGNED_TAXA == (
        "Abies.alba",
        "Picea",
        "Pinus",
        "Alnus.glutinosa",
        "Betula",
        "Carpinus.betulus",
        "Carpinus.orientalis",
        "Castanea",
        "Fagus.sylvatica",
        "Fraxinus",
        "Quercus.deciduous",
        "Quercus.evergreen",
        "Tilia",
        "Ulmus",
    )
    pft_path = (
        REPOSITORY_ROOT / "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv"
    )
    pft_bytes = pft_path.read_bytes()
    assert hashlib.sha256(pft_bytes).hexdigest() == (
        "32eac151566b41c186745dd077fabcddde06f64f9a3a2056699e88dbabd76d4d"
    )
    source_groups = {}
    source_lct = source_pft = ""
    for row in csv.DictReader(io.StringIO(pft_bytes.decode("utf-8"), newline="")):
        source_lct = row["Land-cover types (LCTs)"] or source_lct
        source_pft = row["PFT"] or source_pft
        taxon = row["Plant taxa/Pollen-morphological types"]
        assert taxon not in source_groups
        source_groups[taxon] = (source_lct, source_pft)
    for name in (
        "Picea abies",
        "Abies alba",
        "Pinus sylvestris",
        "Quercus evergreen t.",
    ):
        assert source_groups[name][0] == "Evergreen trees (ET)"
    for name in (
        "Alnus glutinosa",
        "Betula",
        "Carpinus betulus",
        "Carpinus orientalis",
        "Castanea sativa",
        "Fagus sylvatica",
        "Fraxinus",
        "Quercus deciduous t.",
        "Tilia",
        "Ulmus",
    ):
        assert source_groups[name][0] == "Summer-green trees (ST)"
    assert source_groups["Juniperus communis"] == ("Evergreen trees (ET)", "TSE")
    assert source_groups["Ericaceae**"] == ("Evergreen trees (ET)", "MTSE")
    assert source_groups["Buxus sempervirens"] == ("Evergreen trees (ET)", "MTSE")
    assert source_groups["Salix"] == ("Summer-green trees (ST)", "TSD")
    assert source_groups["Corylus avellana"] == ("Summer-green trees (ST)", "TBS")
    assert source_groups["Phillyrea"] == ("Evergreen trees (ET)", "MTBE")
    assert source_groups["Pistacia"] == ("Evergreen trees (ET)", "MTBE")
    product_path = (
        REPOSITORY_ROOT
        / "docs/report/countries/sweden/sweden_land_use_synthesis_v66.json"
    )
    source_path = (
        REPOSITORY_ROOT
        / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    product_raw, source_raw = product_path.read_bytes(), source_path.read_bytes()
    assert (
        hashlib.sha256(product_raw).hexdigest()
        == "c9aa7a1a57aabd0673c4411677da29b8add4a8d604c5db30aab6003a2a4d0380"
    )
    assert (
        hashlib.sha256(source_raw).hexdigest()
        == "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e"
    )
    rows = json.loads(product_raw, parse_float=Decimal)["rows"]
    features = json.loads(source_raw, parse_float=Decimal)["features"]
    source = {item["properties"]["record_id"]: item["properties"] for item in features}
    assert len(source) == len(features)
    targets = [
        "Bjäresjösjön",
        "Gullåkra",
        "Havgårdssjön",
        "Vesums mossar",
        "Östra Ringsjön",
        "Finjasjön",
    ]
    target_ids = {name: index for index, name in enumerate(targets)}
    starts = sorted(
        {start for _, start, _ in PANGAEA_WINDOWS_PRESENT_TO_OLDEST}, reverse=True
    )
    window_ends = {start: end for _, start, end in PANGAEA_WINDOWS_PRESENT_TO_OLDEST}
    assert len(starts) == 25
    slots = {start: index for index, start in enumerate(starts)}
    scale = 10**25

    def exact(value: Decimal | int) -> int:
        with localcontext() as context:
            context.prec = 80
            scaled = Decimal(value) * scale
        assert scaled == scaled.to_integral_value() and scaled >= 0
        return int(scaled)

    by_key: dict[tuple[int, int], dict[str, Any]] = {}
    row_witnesses = []
    for row in rows:
        cell = source[row["landclim_record_id"]]
        grid, slot = int(row["landclim_grid_record_id"]), slots[row["time_start_bp"]]
        assert str(grid) == cell["parent_grid_record_id"]
        assert (row["time_start_bp"], row["time_end_bp"]) == (
            cell["time_start_bp"],
            cell["time_end_bp"],
        )
        assert cell["time_end_bp"] == window_ends[cell["time_start_bp"]]
        assert row["quality_class"] == cell["quality_class"] in {"high", "low"}
        values = cell["reconstruction_values"]
        native_values = {key: float(value) for key, value in values.items()}
        production_source, production_tree = vegetation_proxy_values(
            native_values, available=True
        )
        assert production_source == pytest.approx(
            float(values["ET"]) + float(values["ST"]), rel=0, abs=1e-12
        )
        assert production_tree == pytest.approx(
            sum(float(values[taxon]) for taxon in TREE_ASSIGNED_TAXA), rel=0, abs=1e-12
        )
        witness = {
            "grid": grid,
            "slot": slot,
            "source": exact(values["ET"]) + exact(values["ST"]),
            "tree": sum(exact(values[t]) for t in TREE_ASSIGNED_TAXA),
            "displayed": exact(row["forest_cover"]),
            "high": cell["quality_class"] == "high",
        }
        key = (grid, slot)
        if key in by_key:
            assert by_key[key] == witness
        by_key[key] = witness
        row_witnesses.append(
            {
                "target": target_ids[row["target_name"]],
                "grid": grid,
                "slot": slot,
                "displayed": exact(row["forest_cover"]),
            }
        )
    request = {
        "cells": [by_key[key] for key in sorted(by_key)],
        "rows": sorted(row_witnesses, key=lambda row: (row["target"], row["slot"])),
    }
    page = (
        REPOSITORY_ROOT / "docs/public/nordic-atlas/southern-sweden-land-use/index.md"
    ).read_text(encoding="utf-8")
    caption = " ".join(page.split())
    old, new = request["cells"][2:4]
    source_change = Decimal(new["displayed"] - old["displayed"]) / scale
    tree_change = Decimal(old["tree"] - new["tree"]) / scale
    assert f"increase by {source_change:.6f} percentage points" in caption
    assert f"by approximately {tree_change:.6f} points" in caption
    assert "17 have opposite signs; among 45 high/high-quality pairs, 15 do" in caption
    assert "57 opposite target transitions" in caption
    assert "must not be treated as 57 independent grid transitions" in caption

    def checked(value: dict[str, Any], accepted: bool) -> None:
        result = subprocess.run(
            [checker],
            input=json.dumps(value).encode(),
            capture_output=True,
            timeout=60,
            check=False,
        )
        assert (result.returncode, result.stdout) == (
            (0, b"accepted\n") if accepted else (1, b"rejected\n")
        )

    checked(request, True)
    _assert_published_proxy_export(retained)
    repeated = deepcopy(request)
    repeated["rows"][1] = deepcopy(repeated["rows"][0])
    checked(repeated, False)
    absent = deepcopy(request)
    absent["cells"].pop()
    checked(absent, False)
    changed_join = deepcopy(request)
    changed_join["rows"][0]["displayed"] += 1
    checked(changed_join, False)
    changed_quality = deepcopy(request)
    changed_quality["cells"][0]["high"] = not changed_quality["cells"][0]["high"]
    checked(changed_quality, False)
    tie = deepcopy(request)
    tie["cells"][1]["tree"] = tie["cells"][0]["tree"]
    checked(tie, False)
    changed_definition = deepcopy(request)
    changed_definition["cells"][3]["tree"] += exact(
        source["937075:779:9700-10200-bp"]["reconstruction_values"]["Corylus.avellana"]
    )
    checked(changed_definition, False)


def _assert_published_proxy_export(
    retained: tuple[list[dict[str, Any]], dict[str, dict[str, Any]]],
) -> None:
    from bijux_pollenomics.analysis.fieldwork.land_use.vegetation import (
        BROADLEAVED_TREE_TAXA,
        CONIFER_TAXA,
    )
    from bijux_pollenomics_dev.source_completion.swedish_vegetation_proxy_export import (
        PINS,
        render,
        render_metadata,
    )

    path = (
        REPOSITORY_ROOT
        / "docs/public/nordic-atlas/southern-sweden-land-use/vegetation-proxy-values.csv"
    )
    encoded = render(REPOSITORY_ROOT)
    assert path.read_text(encoding="utf-8") == encoded
    rows = list(csv.DictReader(io.StringIO(encoded, newline="")))
    assert len(rows) == 150
    retained_rows, source = retained
    expected_cells = _join(retained_rows, source)
    for row in rows:
        key = (
            row["landclim_grid_record_id"],
            int(row["time_start_bp"]),
            int(row["time_end_bp"]),
        )
        original, assigned, quality = expected_cells[key]
        assert float(row["source_tree_shrub_cover_percent"]) == original
        assert float(row["tree_assigned_cover_percent"]) == assigned
        assert row["quality_class"] == quality
    metadata_path = path.with_name("vegetation-proxy-values.metadata.json")
    assert metadata_path.read_text(encoding="utf-8") == render_metadata(
        REPOSITORY_ROOT, encoded
    )
    with pytest.raises(ValueError, match="differs from the pinned source"):
        render_metadata(REPOSITORY_ROOT, encoded + "\n")
    metadata = json.loads(metadata_path.read_bytes())
    assert (
        metadata["table_sha256"] == hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    )
    assert metadata["source_sha256"] == {str(key): value for key, value in PINS.items()}
    assert metadata["tree_assigned_conifers"] == list(CONIFER_TAXA)
    assert metadata["tree_assigned_broadleaved_trees"] == list(BROADLEAVED_TREE_TAXA)
    assert (
        metadata["target_window_rows"] == 150 and metadata["unique_grid_windows"] == 50
    )
    assert (
        len({(row["landclim_grid_record_id"], row["time_start_bp"]) for row in rows})
        == 50
    )
    before = next(
        row for row in rows if row["landclim_record_id"] == "937075:779:10200-10700-bp"
    )
    after = next(
        row for row in rows if row["landclim_record_id"] == "937075:779:9700-10200-bp"
    )
    assert float(after["source_tree_shrub_cover_percent"]) > float(
        before["source_tree_shrub_cover_percent"]
    )
    assert float(after["tree_assigned_cover_percent"]) < float(
        before["tree_assigned_cover_percent"]
    )
    page = (path.parent / "index.md").read_text(encoding="utf-8")
    assert "(vegetation-proxy-values.csv)" in page
    assert "(vegetation-proxy-values.metadata.json)" in page
    assert "not independent grid observations" in " ".join(page.split())


def test_published_proxy_export_replays_pinned_source(
    retained: tuple[list[dict[str, Any]], dict[str, dict[str, Any]]],
) -> None:
    _assert_published_proxy_export(retained)


def test_proxy_export_refuses_ambiguous_or_missing_owner_and_window(
    retained: tuple[list[dict[str, Any]], dict[str, dict[str, Any]]],
) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_vegetation_proxy_export import (
        build_rows,
    )

    rows, source = retained
    features = [{"properties": value} for value in source.values()]
    product = {"rows": rows}
    assert len(build_rows(product, {"features": features})) == 150
    with pytest.raises(ValueError, match="Duplicate target/window"):
        build_rows({"rows": [*rows, rows[0]]}, {"features": features})
    with pytest.raises(ValueError, match="roster is incomplete"):
        build_rows({"rows": rows[:-1]}, {"features": features})
    changed = deepcopy(rows)
    changed[0]["landclim_record_id"] = "missing-source"
    with pytest.raises(ValueError, match="unavailable LandClim"):
        build_rows({"rows": changed}, {"features": features})
    changed = deepcopy(rows)
    changed[0]["forest_cover"] += 1
    with pytest.raises(ValueError, match="display and source proxy"):
        build_rows({"rows": changed}, {"features": features})
    with pytest.raises(ValueError, match="Duplicate LandClim"):
        build_rows(product, {"features": [*features, features[0]]})


def test_proxy_export_refuses_changed_pinned_source(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_vegetation_proxy_export import (
        PRODUCT,
        render,
    )

    path = tmp_path / PRODUCT
    path.parent.mkdir(parents=True)
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="source identity differs"):
        render(tmp_path)
