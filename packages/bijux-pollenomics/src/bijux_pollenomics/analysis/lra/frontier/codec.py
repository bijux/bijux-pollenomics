"""Strict serialization and command-line replay of frontier certificates."""

from __future__ import annotations

from .checker import check
from .model import Certificate, History, Problem


def check_document(document: object, *, max_candidates: int = 1_000_000) -> bool:
    """Reconstruct and check a serialized certificate without trusting its status."""
    from fractions import Fraction
    from typing import Any

    from .model import Cell, Detection, Edge, Introduction

    def fields(value: object, expected: set[str]) -> dict[str, Any]:
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("certificate object shape differs")
        return value

    def array(value: object) -> list[Any]:
        if not isinstance(value, list):
            raise ValueError("certificate array shape differs")
        return value

    def rational(value: object) -> Fraction:
        raw = fields(value, {"numerator", "denominator"})
        n, d = raw["numerator"], raw["denominator"]
        if type(n) is not int or type(d) is not int or d <= 0:
            raise ValueError("certificate rational differs")
        result = Fraction(n, d)
        if result.numerator != n or result.denominator != d:
            raise ValueError("certificate rational must be canonical")
        return result

    def history(value: object) -> History | None:
        if value is None:
            return None
        raw = fields(value, {"initial", "starts", "ends", "introductions"})
        return History(
            tuple(array(raw["initial"])),
            tuple(array(raw["starts"])),
            tuple(array(raw["ends"])),
            tuple(array(raw["introductions"])),
        )

    try:
        raw_document = fields(
            document,
            {
                "schema_version",
                "interpretation",
                "problem",
                "certificate",
                "independent_checker_passed",
            },
        )
        if raw_document["schema_version"] != "conditional-frontier-certificate.v1":
            return False
        raw = fields(
            raw_document["problem"],
            {
                "cells",
                "edges",
                "introductions",
                "possible_initial",
                "detections",
                "last_tick",
                "ticks_per_period",
                "allow_abandonment",
                "maximum_introductions",
                "maximum_new_area",
            },
        )
        cells = tuple(
            Cell(**fields(row, {"identity", "area", "x", "y"}))
            for row in array(raw["cells"])
        )
        edges = []
        for row in array(raw["edges"]):
            edge = fields(
                row, {"source", "target", "distance", "minimum_speed", "maximum_speed"}
            )
            edges.append(
                Edge(
                    edge["source"],
                    edge["target"],
                    edge["distance"],
                    rational(edge["minimum_speed"]),
                    rational(edge["maximum_speed"]),
                )
            )
        introductions = []
        for row in array(raw["introductions"]):
            event = fields(row, {"identity", "tick", "cells"})
            introductions.append(
                Introduction(
                    event["identity"], event["tick"], tuple(array(event["cells"]))
                )
            )
        detections = tuple(
            Detection(
                **fields(
                    row,
                    {"cell", "first_tick", "last_tick", "minimum_lag", "maximum_lag"},
                )
            )
            for row in array(raw["detections"])
        )
        problem = Problem(
            cells,
            tuple(edges),
            tuple(introductions),
            tuple(tuple(array(row)) for row in array(raw["possible_initial"])),
            detections,
            raw["last_tick"],
            raw["ticks_per_period"],
            raw["allow_abandonment"],
            raw["maximum_introductions"],
            raw["maximum_new_area"],
        )
        claim = fields(
            raw_document["certificate"],
            {
                "candidate_count",
                "feasible_count",
                "minimum_introductions",
                "minimum_new_area",
                "introduction_witness",
                "area_witness",
            },
        )
        certificate = Certificate(
            claim["candidate_count"],
            claim["feasible_count"],
            claim["minimum_introductions"],
            claim["minimum_new_area"],
            history(claim["introduction_witness"]),
            history(claim["area_witness"]),
        )
        return check(problem, certificate, max_candidates=max_candidates)
    except (TypeError, ValueError, KeyError, OverflowError):
        return False


def main() -> None:
    """Check a JSON certificate supplied by a path or standard input."""
    import argparse
    import json
    from pathlib import Path
    import sys

    def unique_members(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for name, value in pairs:
            if name in result:
                raise ValueError("duplicate certificate field")
            result[name] = value
        return result

    def reject_constant(value: str) -> object:
        raise ValueError("nonfinite certificate value")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "path", nargs="?", help="JSON certificate; standard input if omitted"
    )
    args = parser.parse_args()
    try:
        limit = 4 * 1024 * 1024
        if args.path:
            with Path(args.path).open(encoding="utf-8") as source:
                text = source.read(limit + 1)
        else:
            text = sys.stdin.read(limit + 1)
        if len(text) > limit:
            raise ValueError("certificate exceeds the input limit")
        document = json.loads(
            text, object_pairs_hook=unique_members, parse_constant=reject_constant
        )
        accepted = check_document(document)
    except (OSError, UnicodeError, ValueError):
        accepted = False
    print(
        "frontier-certificate-accepted" if accepted else "frontier-certificate-refused"
    )
    if not accepted:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
