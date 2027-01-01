"""Challenge the published class balance through original source values."""

from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal
from fractions import Fraction
import hashlib
import importlib
from io import TextIOWrapper
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Self, cast
from zipfile import ZipFile

import pytest

from bijux_pollenomics.collection.intake.workbooks import read_xlsx_sheet_rows
from bijux_pollenomics.collection.sources.landclim.time_windows.marquer_current import (
    MARQUER_COVER_TAXA,
    capture_known_marquer,
)
from bijux_pollenomics_dev.landscape_history.landclim import (
    open_land_definitions as definitions,
)
from bijux_pollenomics_dev.landscape_history.landclim import open_land_publication
from bijux_pollenomics_dev.landscape_history.landclim.classification import TAXA
from bijux_pollenomics_dev.landscape_history.landclim.inputs import SOURCE

ROOT = Path(__file__).resolve().parents[5]
SHRUBS = (
    "Buxus.sempervirens",
    "Corylus.avellana",
    "Ericaceae",
    "Juniperus",
    "Phillyrea",
    "Pistacia",
    "Salix",
)


def test_figure_does_not_depend_on_render_date(monkeypatch: pytest.MonkeyPatch) -> None:
    svg = importlib.import_module("pygal.svg")

    row = cast(
        definitions.DirectionRow,
        SimpleNamespace(
            proxy_sign_disagrees=True,
            grid_id="1235",
            younger_window=(0, 100),
            older_window=(100, 350),
            landclim_ii_open_land_pp=Decimal("-6"),
            operational_non_tree_pp=Decimal("13"),
            other_shrubs_pp=Decimal("19"),
        ),
    )

    class FirstDate(date):
        @classmethod
        def today(cls) -> Self:
            return cls(2026, 12, 28)

    class SecondDate(date):
        @classmethod
        def today(cls) -> Self:
            return cls(2026, 12, 29)

    monkeypatch.setattr(svg, "date", FirstDate)
    first = open_land_publication._figure([row])
    monkeypatch.setattr(svg, "date", SecondDate)
    assert open_land_publication._figure([row]) == first


def test_tall_shrub_changes_proxy_without_moving_open_land() -> None:
    old = dict.fromkeys(TAXA, Decimal(0))
    old.update(
        {
            "Betula": Decimal(80),
            "Calluna.vulgaris": Decimal(10),
            "Poaceae": Decimal(7),
            "Secale": Decimal(3),
            "OL": Decimal(20),
            "AL": Decimal(3),
        }
    )
    young = {**old, "Betula": Decimal(70), "Corylus.avellana": Decimal(10)}
    before = definitions.cover_components(old, landclim_ii=True)
    after = definitions.cover_components(young, landclim_ii=True)
    assert before is not None and after is not None
    assert (before.open_land, after.open_land) == (Decimal(20), Decimal(20))
    assert (before.non_tree, after.non_tree) == (Decimal(20), Decimal(30))
    assert before.other_cereals == after.other_cereals == 0
    assert after.open_without_cereals == 17
    young.pop("Cerealia.t")
    assert definitions.cover_components(young, landclim_ii=True) is None
    with pytest.raises(ValueError, match="disagrees"):
        definitions.cover_components({**old, "OL": Decimal(2)}, landclim_ii=True)
    with pytest.raises(ValueError, match="Invalid source cover"):
        definitions.cover_components(
            {**old, "Betula": Decimal(81), "Corylus.avellana": Decimal(-1)},
            landclim_ii=True,
        )


def test_marquer_composition_requires_the_pinned_taxon_population() -> None:
    values = dict.fromkeys(MARQUER_COVER_TAXA, Decimal("0.04"))
    valid = definitions.cover_components(values, landclim_ii=False)
    assert valid is not None
    assert valid.composition_residual == 0
    assert (
        definitions.cover_components(
            dict(reversed(tuple(values.items()))), landclim_ii=False
        )
        == valid
    )

    missing = dict(values)
    missing.pop("Abies")
    assert definitions.cover_components(missing, landclim_ii=False) is None
    substituted = {**missing, "Quercus suber": Decimal("0.04")}
    assert len(substituted) == 25
    assert definitions.cover_components(substituted, landclim_ii=False) is None


@pytest.mark.parametrize("change", ["substituted", "missing", "duplicate", "reordered"])
def test_marquer_workbook_rejects_a_changed_pinned_axis(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, change: str
) -> None:
    axes = list(MARQUER_COVER_TAXA)
    if change == "substituted":
        axes[0] = "Quercus suber"
    elif change == "missing":
        axes.pop(0)
    elif change == "duplicate":
        axes[0] = axes[1]
    else:
        axes[0], axes[1] = axes[1], axes[0]
    monkeypatch.setattr(definitions, "capture_known_marquer", lambda path: object())

    def rows(capture: object, sheet: str) -> list[list[str]]:
        if sheet == "Code time windows":
            return [["window", "code"]] + [
                [f"{younger}-{older}", str(index)]
                for index, (younger, older) in enumerate(definitions.WINDOWS)
            ]
        assert sheet == "REVEALS 36GCs"
        return [["", *axes]]

    monkeypatch.setattr(definitions, "read_xlsx_sheet_rows", rows)
    with pytest.raises(ValueError, match="Marquer cover taxon roster differs"):
        definitions._marquer_sources(tmp_path)


def test_pinned_marquer_workbook_has_the_declared_axis() -> None:
    capture = capture_known_marquer(ROOT / definitions.MARQUER_WORKBOOK)
    assert capture is not None
    assert tuple(read_xlsx_sheet_rows(capture, "REVEALS 36GCs")[0][1:]) == (
        MARQUER_COVER_TAXA
    )


def test_public_comparison_withholds_a_substituted_marquer_taxon(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_rows, footprints = definitions._marquer_sources(ROOT)
    _, retained = definitions.source_rows(ROOT)
    eligible = next(row for row in retained if row.marquer is not None)
    key = next(
        key
        for key, value in original_rows.items()
        if value[0] == eligible.marquer_record_id
    )
    identifier, number, values = original_rows[key]
    substituted = dict(values)
    substituted["Quercus suber"] = substituted.pop("Abies")
    changed = {**original_rows, key: (identifier, number, substituted)}
    monkeypatch.setattr(
        definitions, "_marquer_sources", lambda repository: (changed, footprints)
    )

    _, rows = definitions.source_rows(ROOT)
    result = next(row for row in rows if row.marquer_record_id == identifier)
    assert result.marquer is None
    assert result.marquer_status == "marquer_missing_cover"


def _independent_grid_changes() -> dict[tuple[str, str], tuple[Fraction, Fraction]]:
    path = ROOT / "data/landclim/raw/landclim_ii_reveals_results.zip"
    members = {}
    with ZipFile(path) as archive:
        for index in (1, 2, 3):
            old = f"LANDCLIMII.RV.means.JUN2021/TW{index}.RV.estimates.jun21.csv"
            with archive.open(old) as payload:
                members[index] = {
                    row["LCGRID_ID"]: row
                    for row in csv.DictReader(TextIOWrapper(payload, encoding="utf-8"))
                }
    cases = {}
    for grid, younger, older in (
        ("1235", 1, 2),
        ("831", 1, 2),
        ("1386", 1, 2),
        ("1128", 2, 3),
    ):
        a, b = members[younger][grid], members[older][grid]
        cases[grid, "0–100" if younger == 1 else "100–350"] = (
            Fraction(a["OL"]) - Fraction(b["OL"]),
            sum(
                (Fraction(a[taxon]) - Fraction(b[taxon]) for taxon in SHRUBS),
                Fraction(),
            ),
        )
    return cases


def test_published_source_pairs_and_resealed_peer_refusal(tmp_path: Path) -> None:
    target = tmp_path / "source-products"
    open_land_publication.publish(ROOT, target)
    open_land_publication.verify(ROOT, target)
    with (target / "paired-directions.csv").open(newline="", encoding="utf-8") as file:
        directions = list(csv.DictReader(file))
    differences = {
        (row["grid_id"], row["younger_window"]): row
        for row in directions
        if row["proxy_sign_disagrees"] == "True"
    }
    independent = _independent_grid_changes()
    assert differences.keys() == independent.keys()
    for key, (open_land, shrubs) in independent.items():
        row = differences[key]
        assert Fraction(row["landclim_ii_open_land_pp"]) == open_land
        assert Fraction(row["other_shrubs_pp"]) == shrubs

    marquer = ROOT / definitions.MARQUER_WORKBOOK
    workbook = read_xlsx_sheet_rows(marquer, "REVEALS 36GCs")
    indices = [
        workbook[0].index(label)
        for label in (
            "Artemisia",
            "Calluna vulgaris",
            "Cerealia-t",
            "Cyperaceae",
            "Filipendula",
            "Gramineae",
            "Plantago lanceolata",
            "Plantago media",
            "Plantago montana",
            "Rumex acetosa-t",
            "Secale-t",
        )
    ]
    means = {
        row[0]: sum((Fraction(row[i]) for i in indices), Fraction())
        for row in workbook[1:]
        if row[0] in {"GC31-2", "GC31-3"}
    }
    pair = next(
        row
        for row in directions
        if (row["grid_id"], row["younger_window"]) == ("1178", "100–350")
    )
    assert Fraction(pair["marquer_open_land_pp"]) == (
        100 * (means["GC31-2"] - means["GC31-3"])
    )
    assert pair["published_sign_disagrees"] == "True"
    absent = next(
        row
        for row in directions
        if (row["grid_id"], row["younger_window"]) == ("1285", "0–100")
    )
    assert absent["landclim_ii_status"].startswith("no_pollen_data")
    assert absent["landclim_ii_open_land_pp"] == ""
    receipt_file = target / "receipt.json"
    receipt = json.loads(receipt_file.read_bytes())
    assert receipt["counts"]["marquer"] == {
        "available": 143,
        "marquer_missing_cover": 7,
        "no_matching_marquer_footprint": 500,
    }
    assert receipt["landclim_ii_paired_directions"] == 49
    assert receipt["published_paired_directions"] == 12

    peer = target / "paired-directions.csv"
    original = peer.read_bytes()
    changed = original.replace(b"1235", b"1236")
    assert changed != original
    peer.write_bytes(changed)
    receipt["products_sha256"][peer.name] = hashlib.sha256(changed).hexdigest()
    receipt_file.write_text(json.dumps(receipt), encoding="utf-8")
    with pytest.raises(ValueError, match=peer.name):
        open_land_publication.verify(ROOT, target)


def test_projection_resealed_with_another_grid_refuses(tmp_path: Path) -> None:
    for source in definitions.SOURCE_FILES:
        destination = tmp_path / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source == SOURCE:
            payload = (ROOT / source).read_bytes()
            changed = payload.replace(
                b'"record_id": "900966:GC18:0-100-bp"',
                b'"record_id": "900966:GC19:0-100-bp"',
            )
            assert changed != payload
            destination.write_bytes(changed)
        else:
            destination.symlink_to(ROOT / source)
    with pytest.raises(ValueError, match="projection identity"):
        definitions.source_rows(tmp_path)
