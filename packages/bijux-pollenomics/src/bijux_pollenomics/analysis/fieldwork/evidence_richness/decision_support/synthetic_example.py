"""Reproduce a synthetic evidence-order table and its two-axis SVG figure."""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
from pathlib import Path
from xml.sax.saxutils import escape

from .pareto import Attribute, Candidate, comparisons, utility

AXES = (
    Attribute("chronology evidence", "synthetic score", "higher"),
    Attribute("proxy evidence", "synthetic score", "higher"),
)
CANDIDATES = (
    Candidate("synthetic-a", (Fraction(1), Fraction(0))),
    Candidate("synthetic-b", (Fraction(0), Fraction(1))),
    Candidate("synthetic-c", (Fraction(0), Fraction(0))),
    Candidate("synthetic-d", (None, Fraction(1))),
    Candidate("synthetic-e", (Fraction(1), Fraction(0))),
)
SCENARIOS = {
    "chronology-weighted": (Fraction(2), Fraction(1)),
    "proxy-weighted": (Fraction(1), Fraction(2)),
    "equal": (Fraction(1), Fraction(1)),
}


def write_example(output: Path) -> None:
    """Create a new synthetic evidence packet without replacing previous output."""
    output.mkdir(parents=True, exist_ok=False)
    table = comparisons(AXES, CANDIDATES)
    with (output / "comparison.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            ("candidate", *(candidate.source_id for candidate in CANDIDATES))
        )
        for candidate in CANDIDATES:
            writer.writerow((candidate.source_id, *table[candidate.source_id].values()))
    with (output / "utility.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("candidate", *SCENARIOS))
        for candidate in CANDIDATES:
            writer.writerow(
                (
                    candidate.source_id,
                    *(
                        str(utility(AXES, candidate, weights))
                        if all(value is not None for value in candidate.values)
                        else "unavailable"
                        for weights in SCENARIOS.values()
                    ),
                )
            )
    # The point positions are computed from the same exact synthetic data as the
    # tables; missing coordinates are listed separately rather than plotted at zero.
    points = []
    for candidate in CANDIDATES:
        x, y = candidate.values
        if x is None or y is None:
            continue
        px, py = 100 + int(x * 200), 300 - int(y * 200)
        points.append((px, py, candidate.source_id))
    labels = []
    for px, py in sorted({(x, y) for x, y, _ in points}):
        owners = ", ".join(name for x, y, name in points if (x, y) == (px, py))
        labels.append(
            f'<circle cx="{px}" cy="{py}" r="6" fill="#155d80"/>'
            f'<text x="{px + 10}" y="{py - 10}">{escape(owners)}</text>'
        )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="650" height="400" '
        'viewBox="0 0 650 400" role="img" aria-labelledby="title description">'
        '<title id="title">Synthetic fieldwork evidence comparison</title>'
        '<desc id="description">Two numerical evidence scores; synthetic-d has '
        "missing chronology evidence and is not plotted.</desc>"
        '<rect width="650" height="400" fill="white"/>'
        '<path d="M100 70V300H350" fill="none" stroke="black"/>'
        '<g font-family="sans-serif" font-size="14">'
        '<text x="140" y="340">Chronology evidence (synthetic score)</text>'
        '<text x="105" y="55">Proxy evidence (synthetic score)</text>'
        '<text x="390" y="100">synthetic-d: chronology unknown</text>'
        + "".join(labels)
        + "</g></svg>\n"
    )
    (output / "comparison.svg").write_text(svg, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_example(args.output)


if __name__ == "__main__":
    main()
