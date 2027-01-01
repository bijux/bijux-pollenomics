"""Reconcile open-land definitions on published Swedish grid-window support."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from typing import Final

from bijux_pollenomics.collection.intake.workbooks import read_xlsx_sheet_rows
from bijux_pollenomics.collection.sources.landclim.published_inventory import (
    read_landclim_published_inventory,
)
from bijux_pollenomics.collection.sources.landclim.time_windows.marquer_current import (
    MARQUER_COVER_TAXA,
    capture_known_marquer,
)

from .classification import GROUPS, TAXA
from .inputs import SOURCE, SOURCE_PATHS, WINDOWS, load_cells
from .paired_sensitivity import PINS
from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells

CALLUNA: Final = "Calluna.vulgaris"
LANDCLIM_II_HERBS = GROUPS["non_cereal_herbs"]
OTHER_SHRUBS = tuple(taxon for taxon in GROUPS["shrubs_heath"] if taxon != CALLUNA)
LANDCLIM_II_CROP: Final = ("Secale", "Cerealia.t")
MARQUER_HEATH: Final = "Calluna vulgaris"
MARQUER_HERBS: Final = (
    "Artemisia",
    "Cyperaceae",
    "Filipendula",
    "Gramineae",
    "Plantago lanceolata",
    "Plantago media",
    "Plantago montana",
    "Rumex acetosa-t",
)
MARQUER_CROP: Final = ("Secale-t", "Cerealia-t")
MARQUER_WORKBOOK = "data/landclim/raw/marquer_2017_reveals_taxa_grid_cells.xlsx"
SOURCE_FILES = (*SOURCE_PATHS, PREDECESSOR_RECEIPT, MARQUER_WORKBOOK)
TOLERANCE_PP = Decimal("1e-8")
RECENT_COMPARISONS: Final = (((0, 100), (100, 350)), ((100, 350), (350, 700)))


@dataclass(frozen=True)
class CoverComponents:
    """Open-land components on one represented source denominator, in percent."""

    open_land: Decimal
    cereals: Decimal
    rye: Decimal
    other_cereals: Decimal
    open_without_cereals: Decimal
    calluna: Decimal
    other_herbs: Decimal
    other_shrubs: Decimal | None
    non_tree: Decimal | None
    source_closure_residual: Decimal | None
    composition_residual: Decimal


@dataclass(frozen=True)
class DefinitionRow:
    """Preserve the current grid and both editions' original row locators."""

    grid_id: str
    latitude: float
    longitude: float
    younger_bp: int
    older_bp: int
    landclim_ii_status: str
    landclim_ii_mean_locator: str
    landclim_ii: CoverComponents | None
    marquer_status: str
    marquer_record_id: str | None
    marquer_mean_locator: str | None
    marquer: CoverComponents | None


@dataclass(frozen=True)
class DirectionRow:
    """An eligible or refused contrast on identical within-edition cell support."""

    grid_id: str
    younger_window: tuple[int, int]
    older_window: tuple[int, int]
    landclim_ii_status: str
    landclim_ii_open_land_pp: Decimal | None
    operational_non_tree_pp: Decimal | None
    non_tree_minus_open_land_pp: Decimal | None
    other_shrubs_pp: Decimal | None
    proxy_sign_disagrees: bool | None
    marquer_status: str
    marquer_open_land_pp: Decimal | None
    published_sign_disagrees: bool | None


def cover_components(
    values: Mapping[str, Decimal], *, landclim_ii: bool
) -> CoverComponents | None:
    """Use literal source columns and withhold incomplete compositions.

    Marquer 900966 values are proportions of grid-cell cover. The pinned
    workbook supplies the 25 taxon labels in ``MARQUER_COVER_TAXA``; an
    incomplete or substituted population is unavailable. Mapping order does
    not affect the sum, and the source composition is not reclosed.
    """
    if any(not value.is_finite() or value < 0 for value in values.values()):
        raise ValueError("Invalid source cover cell")
    if landclim_ii:
        heath, herbs, crop = CALLUNA, LANDCLIM_II_HERBS, LANDCLIM_II_CROP
        if not {*TAXA, "OL", "AL"} <= values.keys():
            return None
        total = sum((values[taxon] for taxon in TAXA), Decimal(0))
    else:
        heath, herbs, crop = MARQUER_HEATH, MARQUER_HERBS, MARQUER_CROP
        if values.keys() != set(MARQUER_COVER_TAXA):
            return None
        total = sum(values.values(), Decimal(0))
    denominator = Decimal(100 if landclim_ii else 1)
    if total == 0:
        return None
    composition_residual = (total - denominator) * 100 / denominator
    if landclim_ii and abs(composition_residual) > TOLERANCE_PP:
        raise ValueError("Source cover denominator does not close")

    rye, other_cereals = (values[key] for key in crop)
    calluna = values[heath]
    other_herbs = sum((values[taxon] for taxon in herbs), Decimal(0))
    cereal_sum = rye + other_cereals
    reconstructed_open = cereal_sum + calluna + other_herbs
    if not landclim_ii:
        if reconstructed_open > 1:
            raise ValueError("Marquer open-land source fraction exceeds one")
        return CoverComponents(
            reconstructed_open * 100,
            cereal_sum * 100,
            rye * 100,
            other_cereals * 100,
            (calluna + other_herbs) * 100,
            calluna * 100,
            other_herbs * 100,
            None,
            None,
            None,
            composition_residual,
        )

    open_land, cereals = values["OL"], values["AL"]
    residual = open_land - reconstructed_open
    if abs(cereals - cereal_sum) > TOLERANCE_PP or abs(residual) > TOLERANCE_PP:
        raise ValueError("Native OL or AL disagrees with source taxon components")
    if open_land - cereals < -TOLERANCE_PP or open_land > 100 + TOLERANCE_PP:
        raise ValueError("Native cereal cover is outside native OL")
    other_shrubs = sum((values[taxon] for taxon in OTHER_SHRUBS), Decimal(0))
    return CoverComponents(
        open_land,
        cereals,
        rye,
        other_cereals,
        open_land - cereals,
        calluna,
        other_herbs,
        other_shrubs,
        reconstructed_open + other_shrubs,
        residual,
        composition_residual,
    )


def _marquer_sources(
    repository: Path,
) -> tuple[
    dict[tuple[str, tuple[int, int]], tuple[str, int, dict[str, Decimal]]],
    dict[tuple[float, float], str],
]:
    """Reconcile workbook rows with the retained projection and native axis.

    ``capture_known_marquer`` checks the source edition's exact workbook
    bytes. Projected cell/window values must also match the captured rows.
    Neither check establishes a new ecological interpretation.
    """
    capture = capture_known_marquer(repository / MARQUER_WORKBOOK)
    if capture is None:
        raise ValueError("Public Marquer workbook is unavailable")
    codes = {
        label.replace(" ", ""): code
        for label, code in read_xlsx_sheet_rows(capture, "Code time windows")[1:]
    }
    if set(codes) != {f"{younger}-{older}" for younger, older in WINDOWS} or len(
        set(codes.values())
    ) != len(WINDOWS):
        raise ValueError("Marquer publication window roster differs")
    published = read_xlsx_sheet_rows(capture, "REVEALS 36GCs")
    axes = published[0][1:]
    if tuple(axes) != MARQUER_COVER_TAXA:
        raise ValueError("Marquer cover taxon roster differs")
    workbook = {}
    for number, row in enumerate(published[1:], 2):
        identifier = row[0]
        if identifier in workbook or len(row) > len(axes) + 1:
            raise ValueError("Marquer native cover row is duplicate or overlong")
        workbook[identifier] = (
            number,
            {
                axis: Decimal(value)
                for axis, value in zip(axes, row[1:], strict=False)
                if value not in {"", "No data"}
            },
        )

    center_by_grid: dict[str, tuple[float, float]] = {}
    footprints: dict[tuple[float, float], str] = {}
    rows = json.loads((repository / SOURCE).read_bytes())["features"]
    seen = set()
    for feature in rows:
        properties = feature["properties"]
        if properties["dataset_id"] != "900966" or properties["country"] != "Sweden":
            continue
        grid = properties["parent_grid_record_id"]
        window = (properties["time_start_bp"], properties["time_end_bp"])
        identifier = f"{grid}-{codes[f'{window[0]}-{window[1]}']}"
        if identifier in seen:
            raise ValueError("Marquer projected cell window is duplicated")
        seen.add(identifier)
        _, values = workbook[identifier]
        if {axis: float(value) for axis, value in values.items()} != properties[
            "reconstruction_values"
        ]:
            raise ValueError("Marquer projected values differ from workbook")
        ring = feature["geometry"]["coordinates"][0]
        x, y = ring[0]
        if ring != [[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]:
            raise ValueError("Marquer comparison needs a one-degree source footprint")
        center = (x + 0.5, y + 0.5)
        if (
            center_by_grid.setdefault(grid, center) != center
            or footprints.setdefault(center, grid) != grid
        ):
            raise ValueError("Marquer projected footprint has ambiguous grid ownership")

    accepted = {}
    for grid in center_by_grid:
        for younger, older in WINDOWS:
            identifier = f"{grid}-{codes[f'{younger}-{older}']}"
            number, values = workbook[identifier]
            if values and identifier not in seen:
                raise ValueError(
                    "Marquer projected footprint omits a populated workbook row"
                )
            accepted[grid, (younger, older)] = (identifier, number, values)
    return accepted, footprints


def source_rows(repository: Path) -> tuple[dict[str, str], list[DefinitionRow]]:
    """Read both licensed source editions and pair only identical cell supports."""
    pins = {
        file: hashlib.sha256((repository / file).read_bytes()).hexdigest()
        for file in SOURCE_FILES
    }
    if pins[SOURCE] != PINS[SOURCE]:
        raise ValueError("Retained Swedish grid projection identity changed")
    cells = load_cells(repository)
    reconcile_published_cells(repository, cells)
    inventory = read_landclim_published_inventory(
        repository / "data/landclim/raw",
        predecessor_receipt=repository / PREDECESSOR_RECEIPT,
    )
    native = {(row.cell_id, row.time_window): row for row in inventory.records}
    marquer_rows, marquer_footprints = _marquer_sources(repository)

    results = []
    for cell in cells:
        publication = native[cell.grid_id, f"{cell.younger_bp}-{cell.older_bp} BP"]
        current = None
        current_status = cell.reason if cell.status != "eligible" else "available"
        if cell.status == "eligible":
            current = cover_components(
                {
                    estimate.variable: estimate.mean
                    for estimate in publication.estimates
                },
                landclim_ii=True,
            )
            if current is None:
                raise ValueError("Eligible LandClim II row lacks a complete cover")
        marquer_grid = marquer_footprints.get((cell.longitude, cell.latitude))
        earlier = None
        earlier_id = None
        earlier_locator = None
        earlier_status = "no_matching_marquer_footprint"
        if marquer_grid is not None:
            earlier_id, row_index, values = marquer_rows[
                marquer_grid, (cell.younger_bp, cell.older_bp)
            ]
            earlier_locator = f"REVEALS 36GCs!row={row_index}"
            earlier = cover_components(values, landclim_ii=False)
            earlier_status = (
                "available" if earlier is not None else "marquer_missing_cover"
            )

        results.append(
            DefinitionRow(
                cell.grid_id,
                cell.latitude,
                cell.longitude,
                cell.younger_bp,
                cell.older_bp,
                current_status,
                publication.mean_source_locator,
                current,
                earlier_status,
                earlier_id,
                earlier_locator,
                earlier,
            )
        )

    if pins != {
        file: hashlib.sha256((repository / file).read_bytes()).hexdigest()
        for file in SOURCE_FILES
    }:
        raise ValueError("Source changed during open-land calculation")
    return pins, results


def paired_directions(rows: Sequence[DefinitionRow]) -> list[DirectionRow]:
    """Pair only full endpoint cells, retaining absent and exactly tied cases."""
    lookup = {(row.grid_id, (row.younger_bp, row.older_bp)): row for row in rows}
    if len(lookup) != len(rows):
        raise ValueError("Duplicate grid-window in open-land comparison")
    result = []
    for younger, older in RECENT_COMPARISONS:
        for grid in sorted({row.grid_id for row in rows}, key=int):
            a, b = lookup[grid, younger], lookup[grid, older]
            current = proxy = gap = shrubs = earlier = None
            proxy_differs = published_differs = None
            if a.landclim_ii is not None and b.landclim_ii is not None:
                x, y = a.landclim_ii, b.landclim_ii
                assert x.non_tree is not None and y.non_tree is not None
                assert x.other_shrubs is not None and y.other_shrubs is not None
                current = x.open_land - y.open_land
                proxy = x.non_tree - y.non_tree
                gap = proxy - current
                shrubs = x.other_shrubs - y.other_shrubs
                proxy_differs = current.compare(0) != proxy.compare(0)
            if a.marquer is not None and b.marquer is not None:
                earlier = a.marquer.open_land - b.marquer.open_land
                if current is not None:
                    published_differs = current.compare(0) != earlier.compare(0)
            result.append(
                DirectionRow(
                    grid,
                    younger,
                    older,
                    "available"
                    if current is not None
                    else f"{a.landclim_ii_status}/{b.landclim_ii_status}",
                    current,
                    proxy,
                    gap,
                    shrubs,
                    proxy_differs,
                    "available"
                    if earlier is not None
                    else f"{a.marquer_status}/{b.marquer_status}",
                    earlier,
                    published_differs,
                )
            )
    return result


def definition_counts(rows: Sequence[DefinitionRow]) -> dict[str, dict[str, int]]:
    """Count statuses within the complete declared 2021 grid-window frame."""
    return {
        "landclim_ii": dict(Counter(row.landclim_ii_status for row in rows)),
        "marquer": dict(Counter(row.marquer_status for row in rows)),
    }
