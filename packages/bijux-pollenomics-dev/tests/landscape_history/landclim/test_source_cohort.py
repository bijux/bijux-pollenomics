"""Source-driven Sweden-center cohort membership and explicit exclusions."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from decimal import Decimal
import os
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics.collection.sources.boundaries.store import (
    load_repository_country_boundaries,
)
from bijux_pollenomics.collection.sources.landclim.published_inventory import (
    LandClimPublishedEstimateRow,
    read_landclim_published_inventory,
)
from bijux_pollenomics.collection.sources.landclim.quality import (
    _required_landclim_ii_quality_class,
    landclim_ii_quality_lookup,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells
from bijux_pollenomics_dev.landscape_history.landclim.source_cohort import (
    derive_source_cohort,
)
from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
    PREDECESSOR_RECEIPT,
    reconcile_published_cells,
)


def _row(grid: str, x: str | None, y: str | None) -> LandClimPublishedEstimateRow:
    return cast(
        LandClimPublishedEstimateRow,
        SimpleNamespace(
            cell_id=grid,
            time_window="0-100 BP",
            longitude=Decimal(x) if x is not None else None,
            latitude=Decimal(y) if y is not None else None,
            coordinate_refusal_reason="published_coordinates_missing"
            if x is None
            else None,
        ),
    )


def test_dispositions_keep_exclusions_and_unavailable_coordinates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import source_cohort

    monkeypatch.setattr(
        source_cohort,
        "classify_country",
        lambda x, _y, _b: {10.0: "Sweden", 11.0: "Norway"}.get(x, ""),
    )
    rows = [
        _row("selected", "10", "60"),
        _row("other", "11", "60"),
        _row("boundary", "12", "60"),
        _row("bbox", "3", "60"),
        _row("latitude", "10", "71"),
        _row("missing", None, None),
    ]
    dispositions = derive_source_cohort(rows, {})
    assert [item.disposition for item in dispositions] == [
        "selected",
        "other_country",
        "unassigned_or_boundary",
        "outside_nordic_bbox",
        "outside_study_latitude",
        "coordinate_refused",
    ]
    assert dispositions[1].country == "Norway"
    assert dispositions[-1].coordinate_refusal_reason == "published_coordinates_missing"
    with pytest.raises(ValueError, match="duplicate published source cohort"):
        derive_source_cohort([rows[0], rows[0]], {})


@pytest.mark.skipif(
    os.environ.get("BIJUX_RUN_LANDCLIM_COHORT_REAL") != "1",
    reason="explicit opt-in and source checkout required",
)
def test_retained_source_roster_and_count_preserving_substitution() -> None:
    root_value = os.environ.get("BIJUX_LANDCLIM_REPOSITORY")
    assert root_value
    root = Path(root_value)
    inventory = read_landclim_published_inventory(
        root / "data/landclim/raw", predecessor_receipt=root / PREDECESSOR_RECEIPT
    )
    boundaries = load_repository_country_boundaries(root / "data")
    dispositions = derive_source_cohort(inventory.records, boundaries)
    assert Counter(item.disposition for item in dispositions) == {
        "outside_nordic_bbox": 6950,
        "outside_study_latitude": 450,
        "other_country": 1200,
        "unassigned_or_boundary": 1100,
        "selected": 650,
        "coordinate_refused": 150,
    }
    refused = {
        item.grid_id
        for item in dispositions
        if item.disposition == "coordinate_refused"
    }
    assert len(refused) == 6
    assert {
        item.coordinate_refusal_reason
        for item in dispositions
        if item.disposition == "coordinate_refused"
    } == {"published_coordinates_missing"}
    cells = load_cells(root)
    selected = {
        (item.grid_id, item.window)
        for item in dispositions
        if item.disposition == "selected"
    }
    assert selected == {
        (cell.grid_id, f"{cell.younger_bp}-{cell.older_bp} BP") for cell in cells
    }
    reconcile_published_cells(root, cells)
    replacement = next(
        item.grid_id for item in dispositions if item.disposition == "other_country"
    )
    replacement_rows = {
        row.time_window: row for row in inventory.records if row.cell_id == replacement
    }
    quality = landclim_ii_quality_lookup(
        root / "data/landclim/raw/landclim_ii_grid_cell_quality.xlsx"
    )
    old = cells[0].grid_id
    changed = []
    for cell in cells:
        if cell.grid_id != old:
            changed.append(cell)
            continue
        row = replacement_rows[f"{cell.younger_bp}-{cell.older_bp} BP"]
        assert row.longitude is not None and row.latitude is not None
        source_quality = _required_landclim_ii_quality_class(
            quality,
            grid_id=row.cell_id,
            time_window=row.time_window,
            longitude_token=row.mean_longitude_token,
            latitude_token=row.mean_latitude_token,
        )
        changed.append(
            replace(
                cell,
                grid_id=row.cell_id,
                longitude=float(row.longitude),
                latitude=float(row.latitude),
                quality=source_quality,
                estimates={
                    value.variable: float(value.mean) for value in row.estimates
                },
                standard_errors={
                    value.variable: float(value.standard_error)
                    for value in row.estimates
                },
            )
        )
    assert len({cell.grid_id for cell in changed}) == 26 and len(changed) == 650
    with pytest.raises(ValueError, match="published source cohort membership differs"):
        reconcile_published_cells(root, tuple(changed))
