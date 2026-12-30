"""Exact temporal indices for a fixed supported LandClim grid population."""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
from pathlib import Path
from typing import TypedDict

from .aggregation import band_index, cell_area_km2
from .classification import CLOSURE_TOLERANCE_PP, GROUPS, TAXA
from .inputs import SOURCE, WINDOWS, CellWindow, load_cells
from .source_correspondence import reconcile_published_cells

Window = tuple[int, int]
Composition = tuple[Fraction, ...]


@dataclass(frozen=True, slots=True)
class Trajectory:
    """Indices and total variation distances in fractions of cover."""

    equal_window_mean: Composition
    duration_weighted_index: Composition
    total_path_variation: Fraction
    endpoint_distance: Fraction
    reversal_excess: Fraction


@dataclass(frozen=True, slots=True)
class BandTrajectory:
    """Fixed population, retained exclusions and paired temporal descriptions."""

    band: tuple[int, int]
    included: tuple[str, ...]
    excluded: dict[str, tuple[tuple[Window, str], ...]]
    area_weights_km2: dict[str, Fraction]
    profile: tuple[Composition, ...]
    taxa: Trajectory | None
    groups: Trajectory | None
    maximum_closure_residual_pp: Fraction


class TrajectoryReplay(TypedDict):
    """Identify the source, support, axes and temporal indices."""

    source_sha256: str
    windows_present_to_past: tuple[Window, ...]
    taxa: tuple[str, ...]
    groups: tuple[str, ...]
    bands: list[BandTrajectory]


def _durations(windows: tuple[Window, ...]) -> tuple[int, ...]:
    if (
        len(windows) < 2
        or any(
            type(a) is not int or type(b) is not int or a < 0 or a >= b
            for a, b in windows
        )
        or any(a[1] != b[0] for a, b in zip(windows[:-1], windows[1:], strict=True))
    ):
        raise ValueError("Expected contiguous positive windows in increasing BP order")
    return tuple(b - a for a, b in windows)


def trajectory(
    windows: tuple[Window, ...], covers: tuple[Composition, ...]
) -> Trajectory:
    """Compare bin summaries on one partition and one ordered window roster.

    Half the L1 length gives total variation between each pair of compositions.
    It obeys the triangle inequality, so the path can only be longer than
    its endpoint distance. Grouping by partition can shorten each leg and
    the endpoint by different amounts. Duration weighting treats each bin
    estimate as a constant index; it adds no within-bin time support.
    """
    durations = _durations(windows)
    if (
        len(covers) != len(windows)
        or not covers
        or not covers[0]
        or any(
            len(row) != len(covers[0])
            or any(type(value) is not Fraction or value < 0 for value in row)
            or sum(row) != 1
            for row in covers
        )
    ):
        raise ValueError(
            "Each ordered window needs a composition on the same closed axis"
        )

    def distance(before: Composition, after: Composition) -> Fraction:
        return (
            sum((abs(x - y) for x, y in zip(before, after, strict=True)), Fraction())
            / 2
        )

    columns = tuple(zip(*covers, strict=True))
    path = sum(
        (distance(a, b) for a, b in zip(covers[:-1], covers[1:], strict=True)),
        Fraction(),
    )
    endpoints = distance(covers[0], covers[-1])
    return Trajectory(
        tuple(sum(values, Fraction()) / len(covers) for values in columns),
        tuple(
            sum((x * d for x, d in zip(values, durations, strict=True)), Fraction())
            / sum(durations)
            for values in columns
        ),
        path,
        endpoints,
        path - endpoints,
    )


def _profile(cell: CellWindow) -> tuple[Composition, Fraction]:
    shares = tuple(Fraction.from_float(cell.estimates[name]) for name in TAXA)
    total = sum(shares, Fraction())
    residual = abs(total - 100)
    if (
        any(v < 0 for v in shares)
        or total <= 0
        or residual > Fraction(CLOSURE_TOLERANCE_PP)
    ):
        raise ValueError("Temporal input is outside the admitted closure envelope")
    return tuple(x / total for x in shares), residual


def replay(repository: Path, windows: tuple[Window, ...]) -> TrajectoryReplay:
    """Use the same area weights and complete grid intersection in every window."""
    _durations(windows)
    if any(window not in WINDOWS for window in windows):
        raise ValueError("Window is outside the maintained LandClim calendar")
    cells = load_cells(repository)
    reconcile_published_cells(repository, cells)
    bands = []
    for i in range(5):
        rows: dict[str, dict[Window, CellWindow]] = {}
        for cell in cells:
            window = (cell.younger_bp, cell.older_bp)
            if window in windows and band_index(cell.latitude, 5) == i:
                rows.setdefault(cell.grid_id, {})[window] = cell
        weights, exclusions, profiles = {}, {}, {}
        maximum_residual = Fraction()
        for grid, owners in sorted(rows.items()):
            reasons = tuple(
                (window, owners[window].status if window in owners else "absent")
                for window in windows
                if window not in owners or owners[window].status != "eligible"
            )
            if reasons:
                exclusions[grid] = reasons
                continue
            centers = {(row.longitude, row.latitude) for row in owners.values()}
            if len(centers) != 1:
                raise ValueError("Temporal grid center changed across windows")
            weights[grid] = Fraction.from_float(
                cell_area_km2(owners[windows[0]].latitude)
            )
            represented = [_profile(owners[window]) for window in windows]
            profiles[grid] = [values for values, _ in represented]
            maximum_residual = max(
                maximum_residual, *(residual for _, residual in represented)
            )
        taxa = grouped = None
        profile: tuple[Composition, ...] = ()
        if weights:
            total = sum(weights.values(), Fraction())
            profile = tuple(
                tuple(
                    sum(
                        (weights[g] * profiles[g][i_window][j] for g in weights),
                        Fraction(),
                    )
                    / total
                    for j in range(len(TAXA))
                )
                for i_window in range(len(windows))
            )
            taxa = trajectory(windows, profile)
            group_profile = tuple(
                tuple(
                    sum((row[TAXA.index(name)] for name in members), Fraction())
                    for members in GROUPS.values()
                )
                for row in profile
            )
            grouped = trajectory(windows, group_profile)
            if (
                grouped.total_path_variation > taxa.total_path_variation
                or grouped.endpoint_distance > taxa.endpoint_distance
            ):
                raise ValueError("Grouping increased a total variation distance")
        bands.append(
            BandTrajectory(
                (55 + 3 * i, 58 + 3 * i),
                tuple(weights),
                exclusions,
                weights,
                profile,
                taxa,
                grouped,
                maximum_residual,
            )
        )
    return {
        "source_sha256": hashlib.sha256((repository / SOURCE).read_bytes()).hexdigest(),
        "windows_present_to_past": windows,
        "taxa": TAXA,
        "groups": tuple(GROUPS),
        "bands": bands,
    }
