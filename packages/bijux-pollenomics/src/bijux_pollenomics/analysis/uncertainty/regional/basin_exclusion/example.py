"""Reproducible synthetic fixed-target exclusion table and sensitivity figure."""

import csv
from fractions import Fraction as Q
from io import StringIO

from .checker import check
from .model import Observation, State, assess


def synthetic_inputs() -> tuple[tuple[Observation, ...], tuple[State, ...]]:
    """Return two joint states and three hypothetical basin owners."""
    observations = (
        Observation("A-core-1", "A", Q(0), Q(0)),
        Observation("A-core-2", "A", Q(0), Q(0)),
        Observation("B-record", "B", Q(0), Q(1)),
        Observation("C-record", "C", Q(0), Q(1)),
    )
    states = (
        State(
            "increase",
            "shared-age-1",
            "shared-ppe-1",
            "shared-geometry-1",
            Q(2, 5),
            Q(3, 5),
            (
                ("A-core-1", Q(0)),
                ("A-core-2", Q(0)),
                ("B-record", Q(1, 2)),
                ("C-record", Q(1, 2)),
            ),
            (
                ("north", Q(1, 2), Q(2, 5), Q(3, 5)),
                ("south", Q(1, 2), Q(2, 5), Q(3, 5)),
            ),
        ),
        State(
            "decrease",
            "shared-age-2",
            "shared-ppe-2",
            "shared-geometry-2",
            Q(3, 5),
            Q(2, 5),
            (
                ("A-core-1", Q(1)),
                ("A-core-2", Q(1)),
                ("B-record", Q(1, 2)),
                ("C-record", Q(1, 2)),
            ),
            (
                ("north", Q(1, 2), Q(3, 5), Q(2, 5)),
                ("south", Q(1, 2), Q(3, 5), Q(2, 5)),
            ),
        ),
    )
    return observations, states


def synthetic_csv() -> str:
    """Return the checked exhaustive one-basin table, without empirical claims."""
    observations, states = synthetic_inputs()
    result = assess(observations, states, 1)
    if not check(observations, states, result):
        raise ValueError("synthetic exclusion certificate differs")
    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        (
            "excluded_basin",
            "retained_basins",
            "retained_records",
            "fixed_target_cells",
            "fixed_target_area",
            "status",
            "compatible_states",
            "minimum_national_change",
            "witness",
        )
    )
    for row in result.results:
        kept = tuple(item for item in observations if item.basin not in row.excluded)
        writer.writerow(
            (
                "none" if not row.excluded else row.excluded[0],
                len({item.basin for item in kept}),
                len(kept),
                len(states[0].target_cells),
                str(sum((cell[1] for cell in states[0].target_cells), Q(0))),
                row.status,
                ";".join(row.compatible),
                "" if row.minimum is None else str(row.minimum),
                "" if row.witness is None else row.witness,
            )
        )
    return output.getvalue()


def synthetic_svg() -> str:
    """Show the two exact conditional lower bounds in a nonhistorical schematic."""
    observations, states = synthetic_inputs()
    result = assess(observations, states, 1)
    if not check(observations, states, result):
        raise ValueError("synthetic exclusion certificate differs")
    bounds = {
        "none" if not row.excluded else row.excluded[0]: row.minimum
        for row in result.results
    }
    if bounds != {"none": Q(1, 5), "A": Q(-1, 5), "B": Q(1, 5), "C": Q(1, 5)}:
        raise ValueError("synthetic exclusion figure inputs differ")
    return """<svg xmlns="http://www.w3.org/2000/svg" width="580" height="180" viewBox="0 0 580 180" role="img" aria-label="Synthetic basin-exclusion bounds">
<title>Conditional synthetic basin-exclusion bounds</title>
<rect width="580" height="180" fill="white"/>
<text x="20" y="25" font-family="sans-serif" font-size="16">Synthetic fixed-target lower bounds; not Swedish estimates</text>
<line x1="300" x2="300" y1="40" y2="160" stroke="#444"/>
<text x="20" y="65" font-family="sans-serif">No exclusion</text><rect x="300" y="50" width="90" height="18" fill="#356b93"/><text x="400" y="65" font-family="sans-serif">+1/5</text>
<text x="20" y="95" font-family="sans-serif">Exclude basin A</text><rect x="210" y="80" width="90" height="18" fill="#a24936"/><text x="165" y="95" font-family="sans-serif">−1/5</text>
<text x="20" y="125" font-family="sans-serif">Exclude basin B</text><rect x="300" y="110" width="90" height="18" fill="#356b93"/><text x="400" y="125" font-family="sans-serif">+1/5</text>
<text x="20" y="155" font-family="sans-serif">Exclude basin C</text><rect x="300" y="140" width="90" height="18" fill="#356b93"/><text x="400" y="155" font-family="sans-serif">+1/5</text>
</svg>
"""


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("format", choices=("csv", "svg"))
    args = parser.parse_args()
    print(synthetic_csv() if args.format == "csv" else synthetic_svg(), end="")
