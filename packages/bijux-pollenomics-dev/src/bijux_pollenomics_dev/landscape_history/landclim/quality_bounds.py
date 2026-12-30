"""Bound eligible modeled cover from the high-quality subset alone."""

from collections.abc import Iterable
from fractions import Fraction
from math import fsum, inf, isfinite, nextafter
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from .inputs import CellWindow


class MetricBounds(TypedDict):
    """Marginal bounds and descriptive means in percent cover."""

    bounds: tuple[float, float]
    high_mean: float | None
    all_mean: float


class JointQualitySupport(TypedDict):
    """Exact rational polygon vertices on the AL/OL percentage axis."""

    unit: str
    vertices: list[dict[str, str]]


class QualityBounds(TypedDict):
    """Eligible-area fraction and marginal cover bounds."""

    high_area_fraction: float
    joint_support: JointQualitySupport
    OL: MetricBounds
    AL: MetricBounds


class QualityBand(TypedDict):
    """Area and membership of one source-window latitude band."""

    south_latitude: int
    north_latitude: int
    eligible_grid_ids: list[str]
    high_grid_ids: list[str]
    normalized_weights: dict[str, float]
    excluded_grid_ids: list[str]
    eligible_area_km2: float
    excluded_area_km2: float
    bounds: QualityBounds | None


def bound_quality(rows: Iterable[tuple[float, bool, float, float]]) -> QualityBounds:
    """Use high-cell values and arbitrary nested covers on remaining cells."""
    cells = list(rows)
    if not cells or any(
        not all(isfinite(v) for v in (w, ol, al))
        or w <= 0
        or not isinstance(high, bool)
        or not 0 <= al <= ol <= 100
        for w, high, ol, al in cells
    ):
        raise ValueError("Expected positive areas and nested modeled AL and OL")

    def rational(value: float) -> Fraction:
        try:
            return Fraction(value)
        except TypeError:
            numerator, denominator = value.as_integer_ratio()
            return Fraction(numerator, denominator)

    exact = [
        (rational(w), high, rational(ol), rational(al)) for w, high, ol, al in cells
    ]
    zero = Fraction(0)
    area = sum((w for w, _, _, _ in exact), zero)
    high_area = sum((w for w, high, _, _ in exact if high), zero)
    low_area = sum((w for w, high, _, _ in exact if not high), zero)

    def rounded(value: Fraction, *, direction: int = 0) -> float:
        result = float(value)
        if direction < 0 and Fraction(result) > value:
            return nextafter(result, -inf)
        if direction > 0 and Fraction(result) < value:
            return nextafter(result, inf)
        if direction == 0 and value and result == 0:
            raise ValueError("Positive modeled quantity is not representable")
        return result

    def metric(*, cereal: bool) -> MetricBounds:
        """Compute one marginal interval with the same eligible denominator."""
        known = sum(
            (w * (al if cereal else ol) for w, high, ol, al in exact if high), zero
        )
        total = sum((w * (al if cereal else ol) for w, _, ol, al in exact), zero)
        return {
            "bounds": (
                rounded(known / area, direction=-1),
                rounded((known + 100 * low_area) / area, direction=1),
            ),
            "high_mean": rounded(known / high_area) if high_area else None,
            "all_mean": rounded(total / area),
        }

    high_fraction = rounded(high_area / area)
    if low_area and high_fraction == 1:
        raise ValueError("Low-quality area fraction is not representable")
    known_al = sum((w * al for w, high, _, al in exact if high), zero) / area
    known_ol = sum((w * ol for w, high, ol, _ in exact if high), zero) / area
    unknown_span = 100 * low_area / area
    joint_support: JointQualitySupport = {
        "unit": "percentage_cover",
        "vertices": [
            {"AL": str(known_al), "OL": str(known_ol)},
            {"AL": str(known_al), "OL": str(known_ol + unknown_span)},
            {"AL": str(known_al + unknown_span), "OL": str(known_ol + unknown_span)},
        ],
    }
    return {
        "high_area_fraction": high_fraction,
        "joint_support": joint_support,
        "OL": metric(cereal=False),
        "AL": metric(cereal=True),
    }


def complete_nested_cover(
    support: JointQualitySupport, target_al: Fraction, target_ol: Fraction
) -> tuple[Fraction, Fraction] | None:
    """Assign every low-quality eligible cell the same exact (AL, OL) pair.

    After subtracting the known contributions, every feasible target is
    the weighted mean of nested low-quality covers. The nested triangle is
    convex. Conversely, assigning its required mean to every low-quality
    cell attains the target, including all endpoints. Unknown geography
    contributes neither area nor cover. No assignment is needed when
    the eligible population has no low-quality area.
    """
    if type(target_al) is not Fraction or type(target_ol) is not Fraction:
        raise ValueError("Expected an exact rational target")
    if support["unit"] != "percentage_cover" or len(support["vertices"]) != 3:
        raise ValueError("Expected one exact nested percentage triangle")
    ((base_al, base_ol), (corner_al, top_ol), (top_al, corner_ol)) = (
        (Fraction(vertex["AL"]), Fraction(vertex["OL"]))
        for vertex in support["vertices"]
    )
    span = top_ol - base_ol
    if (
        corner_al != base_al
        or corner_ol != top_ol
        or top_al - base_al != span
        or not 0 <= base_al <= base_ol <= top_ol <= 100
    ):
        raise ValueError("Nested percentage triangle has invalid vertices")
    low_al, low_ol = target_al - base_al, target_ol - base_ol
    if not 0 <= low_al <= low_ol <= span:
        raise ValueError("Target is outside the closed nested percentage triangle")
    return (100 * low_al / span, 100 * low_ol / span) if span else None


def summarize_quality(
    cells: tuple["CellWindow", ...], window: tuple[int, int]
) -> list[QualityBand]:
    """Report five bands, including excluded geography and empty populations."""
    from .aggregation import band_index, cell_area_km2

    window_cells = [c for c in cells if (c.younger_bp, c.older_bp) == window]
    if len({c.grid_id for c in window_cells}) != len(window_cells):
        raise ValueError("Duplicate grid identity in quality window")
    if len({(c.longitude, c.latitude) for c in window_cells}) != len(window_cells):
        raise ValueError("Duplicate physical center in quality window")
    result: list[QualityBand] = []
    for band in range(5):
        members = [c for c in window_cells if band_index(c.latitude, 5) == band]
        eligible = [c for c in members if c.status == "eligible"]
        if any(c.quality not in ("high", "low") for c in eligible):
            raise ValueError("Eligible cells require a known quality class")
        values = [
            (
                cell_area_km2(c.latitude),
                c.quality == "high",
                c.estimates["OL"],
                c.estimates["AL"],
            )
            for c in eligible
        ]
        result.append(
            {
                "south_latitude": 55 + 3 * band,
                "north_latitude": 58 + 3 * band,
                "eligible_grid_ids": sorted(c.grid_id for c in eligible),
                "normalized_weights": {
                    c.grid_id: cell_area_km2(c.latitude)
                    / fsum(row[0] for row in values)
                    for c in eligible
                },
                "high_grid_ids": sorted(
                    c.grid_id for c in eligible if c.quality == "high"
                ),
                "excluded_grid_ids": sorted(
                    c.grid_id for c in members if c.status != "eligible"
                ),
                "eligible_area_km2": fsum(row[0] for row in values),
                "excluded_area_km2": fsum(
                    cell_area_km2(c.latitude) for c in members if c.status != "eligible"
                ),
                "bounds": bound_quality(values) if values else None,
            }
        )
    return result


def main() -> None:
    """Reconcile published inputs and print each band and source window."""
    import argparse
    import hashlib
    import json
    from pathlib import Path

    from .inputs import SOURCE_PATHS, WINDOWS, load_cells
    from .source_correspondence import PREDECESSOR_RECEIPT, reconcile_published_cells
    from .turnover import calculation_pins

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    root = parser.parse_args().repository.resolve()
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)
    own_path = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/quality_bounds.py"

    def pins() -> dict[str, str]:
        """Capture the exact source inputs consumed by this calculation."""
        return {
            path: hashlib.sha256((root / path).read_bytes()).hexdigest()
            for path in paths
        }

    source = pins()
    code = calculation_pins(root)
    own = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if hashlib.sha256((root / own_path).read_bytes()).hexdigest() != own:
        raise ValueError("Runtime quality bounds source differs from repository")
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    rows = [
        {"window_bp": window, "bands": summarize_quality(cells, window)}
        for window in WINDOWS
    ]
    if (
        source != pins()
        or code != calculation_pins(root)
        or hashlib.sha256((root / own_path).read_bytes()).hexdigest() != own
    ):
        raise ValueError("Source bytes changed during execution")
    print(
        json.dumps(
            {
                "source": "10.1594/PANGAEA.937075",
                "source_sha256": source,
                "calculation_sha256": {**code, own_path: own},
                "windows": rows,
            },
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
