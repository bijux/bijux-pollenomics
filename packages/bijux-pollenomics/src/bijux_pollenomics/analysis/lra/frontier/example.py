"""Reproducible schematic for one conditional synthetic frontier."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from fractions import Fraction
import json

from .checker import check
from .model import Cell, Detection, Edge, Introduction, Problem, optimize


def example_problem() -> Problem:
    """Describe three abstract cells, not a historical or spatial reconstruction."""
    return Problem(
        cells=(Cell("A", 1, 0, 0), Cell("B", 9, 1, 0), Cell("C", 1, 2, 0)),
        edges=(
            Edge("A", "B", 1, Fraction(1), Fraction(1)),
            Edge("B", "C", 1, Fraction(1), Fraction(1)),
        ),
        introductions=(Introduction("external-C", 2, ("C",)),),
        possible_initial=(("A",),),
        detections=(Detection("C", 2, 2, 0, 0),),
        last_tick=2,
        ticks_per_period=2,
        allow_abandonment=False,
    )


def synthetic_map_svg() -> str:
    """Render the two verified objective witnesses as a schematic SVG."""
    problem = example_problem()
    result = optimize(problem)
    if not check(problem, result):
        raise ValueError("the synthetic frontier certificate did not verify")
    intro, area = result.introduction_witness, result.area_witness
    assert intro is not None and area is not None
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 180" role="img" aria-labelledby="title desc">',
        '<title id="title">Synthetic finite frontier witnesses</title>',
        '<desc id="desc">Abstract cells, not a historical map. The objectives have different optimal witnesses.</desc>',
        '<rect width="480" height="180" fill="white"/>',
        '<g font-family="sans-serif" font-size="13" fill="#172b42">',
        '<text x="12" y="20">Synthetic cells; no historical inference</text>',
    ]
    for y, title, witness in (
        (65, f"Minimum introductions: {result.minimum_introductions}", intro),
        (135, f"Minimum new area: {result.minimum_new_area}", area),
    ):
        svg.append(f'<text x="12" y="{y - 20}">{title}</text>')
        svg.append(f'<path d="M 100 {y} H 380" fill="none" stroke="#788a9b"/>')
        for index, (cell, start) in enumerate(
            zip(problem.cells, witness.starts, strict=True)
        ):
            x = 100 + 140 * index
            color = "#366a91" if start is not None else "#ffffff"
            text = "#ffffff" if start is not None else "#172b42"
            svg.append(
                f'<circle cx="{x}" cy="{y}" r="17" fill="{color}" stroke="#172b42"/>'
            )
            svg.append(
                f'<text x="{x}" y="{y + 5}" text-anchor="middle" fill="{text}">{cell.identity}</text>'
            )
        svg.append(
            f'<text x="405" y="{y + 5}">events: {len(witness.introductions)}</text>'
        )
    svg.extend(("</g>", "</svg>"))
    return "\n".join(svg) + "\n"


def synthetic_certificate_json() -> str:
    """Serialize the declared finite problem and its independently checked result."""
    problem = example_problem()
    certificate = optimize(problem)
    if not check(problem, certificate):
        raise ValueError("the synthetic frontier certificate did not verify")

    def encode(value: object) -> object:
        if isinstance(value, Fraction):
            return {"numerator": value.numerator, "denominator": value.denominator}
        raise TypeError("the synthetic frontier contains an unsupported value")

    return (
        json.dumps(
            {
                "schema_version": "conditional-frontier-certificate.v1",
                "interpretation": "synthetic finite model; no historical inference",
                "problem": asdict(problem),
                "certificate": asdict(certificate),
                "independent_checker_passed": True,
            },
            default=encode,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )


def main() -> None:
    """Print the synthetic schematic or exact certificate."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("svg", "json"), default="svg")
    args = parser.parse_args()
    print(
        synthetic_map_svg() if args.format == "svg" else synthetic_certificate_json(),
        end="",
    )


if __name__ == "__main__":
    main()
