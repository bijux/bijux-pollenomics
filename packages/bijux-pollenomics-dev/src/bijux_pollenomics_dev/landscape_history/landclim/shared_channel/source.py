"""Bind the binary channel to the maintained LandClim turnover cohort."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from ..classification import classify_means
from ..inputs import SOURCE_PATHS, WINDOWS, load_cells
from ..source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells
from ..turnover import calculation_pins, summarize_turnover
from . import binary
from .binary import ChannelResult, Margin, analyze


@dataclass(frozen=True)
class SourcePanel:
    """Represented cohort, source identities and conditional channel result."""

    first_window: tuple[int, int]
    second_window: tuple[int, int]
    source_sha256: tuple[tuple[str, str], ...]
    calculation_sha256: tuple[tuple[str, str], ...]
    channel: ChannelResult


def source_panel(
    repository: Path, *, first: tuple[int, int], second: tuple[int, int]
) -> SourcePanel:
    """Reconcile the maintained cohort and reclose two represented groups.

    The binary partition is hypothetical; it is not a five-category channel or
    an observed individual land transition. The exact reclosure uses the
    represented grouped binary64 values, not source rounding uncertainty.
    """
    root = repository.resolve()
    if (
        any(
            type(window) is not tuple
            or len(window) != 2
            or any(type(value) is not int for value in window)
            or window not in WINDOWS[:8]
            for window in (first, second)
        )
        or first == second
    ):
        raise ValueError("Two distinct recent source windows are required")
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)

    def pins() -> dict[str, str]:
        return {
            str(path): sha256((root / path).read_bytes()).hexdigest() for path in paths
        }

    before = pins()
    calculation_before = calculation_pins(root)

    def local_code() -> dict[str, str]:
        result = {}
        for filename in (Path(__file__), Path(binary.__file__)):
            relative = filename.resolve().relative_to(root)
            result[str(relative)] = sha256(filename.read_bytes()).hexdigest()
        return result

    calculation_before.update(local_code())
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    bands = summarize_turnover(cells, first, second)
    ids = tuple(sorted(grid for band in bands for grid in band["grid_ids"]))
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("Turnover cohort is empty or repeats a cell")
    lookup = {(cell.grid_id, (cell.younger_bp, cell.older_bp)): cell for cell in cells}
    rows = []
    for identity in ids:
        fractions = []
        for window in (first, second):
            cell = lookup[(identity, window)]
            if cell.status != "eligible":
                raise ValueError("Turnover cell disposition differs")
            grouped = classify_means(cell.estimates)
            tree, other = grouped["tree_assigned"], grouped["non_tree"]
            if tree is None or other is None:
                raise ValueError("Binary source partition is incomplete")
            t, n = Fraction.from_float(float(tree)), Fraction.from_float(float(other))
            if t < 0 or n < 0 or t + n <= 0:
                raise ValueError("Binary source partition has invalid represented mass")
            fractions.append(t / (t + n))
        rows.append(Margin(identity, fractions[0], fractions[1]))
    result = analyze(("tree_assigned", "non_tree"), tuple(rows))
    calculation_after = calculation_pins(root)
    calculation_after.update(local_code())
    if before != pins() or calculation_before != calculation_after:
        raise ValueError("Source bytes or runtime calculation changed during execution")
    return SourcePanel(
        first,
        second,
        tuple(sorted(before.items())),
        tuple(sorted(calculation_before.items())),
        result,
    )
