"""Bind exact cancellation attribution to a maintained matched LandClim cohort."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
from pathlib import Path
import sys
from typing import Any

from . import cancellation_attribution, taxon_contraction, turnover
from .aggregation import cell_area_km2
from .cancellation_attribution import (
    Attribution,
    CellTransition,
    attribute_cancellation,
)
from .classification import GROUPS, TAXA
from .inputs import SOURCE_PATHS, load_cells
from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells


@dataclass(frozen=True)
class MatchedAttribution:
    """Source identities, maintained owner output and exact represented result."""

    source_sha256: dict[str, str]
    calculation_sha256: dict[str, str]
    owner_summary: dict[str, Any]
    attribution: Attribution


def _sources(root: Path) -> dict[str, str]:
    return {
        str(path): hashlib.sha256((root / path).read_bytes()).hexdigest()
        for path in (*SOURCE_PATHS, PREDECESSOR_RECEIPT)
    }


def _calculation_sources(root: Path) -> dict[str, str]:
    pins = turnover.calculation_pins(root)
    prefix = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim"
    for module in (sys.modules[__name__], cancellation_attribution, taxon_contraction):
        if module.__file__ is None:
            raise ValueError("Cancellation runtime source has no identity")
        source = Path(module.__file__)
        relative = f"{prefix}/{module.__name__.rsplit('.', 1)[-1]}.py"
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if hashlib.sha256((root / relative).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Cancellation runtime source differs: {relative}")
        pins[relative] = digest
    return pins


def matched_band(
    repository: Path,
    first: tuple[int, int],
    second: tuple[int, int],
    south_latitude: int,
) -> MatchedAttribution:
    """Use the actual turnover owner's fixed cohort, windows and area weights.

    Exact results are conditional on the represented binary64 inputs; the owner
    uses its own rounded aggregation and is not asserted to be exact-real.
    """
    root = repository.absolute()
    if root.resolve(strict=True) != root:
        raise ValueError("A physical repository is required")
    source_before = _sources(root)
    calculation_before = _calculation_sources(root)
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    summaries = turnover.summarize_turnover(cells, first, second)
    matches = [row for row in summaries if row["south_latitude"] == south_latitude]
    if len(matches) != 1 or not matches[0]["grid_ids"]:
        raise ValueError("One nonempty maintained latitude cohort is required")
    summary = matches[0]
    lookup = {(cell.grid_id, (cell.younger_bp, cell.older_bp)): cell for cell in cells}
    transitions = {}
    for grid_id in summary["grid_ids"]:
        before, after = lookup[(grid_id, first)], lookup[(grid_id, second)]
        if (before.longitude, before.latitude) != (after.longitude, after.latitude):
            raise ValueError("Matched grid center differs between windows")
        transitions[grid_id] = CellTransition(
            {taxon: Fraction.from_float(before.estimates[taxon]) for taxon in TAXA},
            {taxon: Fraction.from_float(after.estimates[taxon]) for taxon in TAXA},
            Fraction.from_float(cell_area_km2(before.latitude)),
        )
    result = attribute_cancellation(transitions, GROUPS)
    if (
        len(result["grid_ids"]) != summary["count"]
        or source_before != _sources(root)
        or calculation_before != _calculation_sources(root)
    ):
        raise ValueError("Matched source or calculation identity changed")
    return MatchedAttribution(source_before, calculation_before, summary, result)
