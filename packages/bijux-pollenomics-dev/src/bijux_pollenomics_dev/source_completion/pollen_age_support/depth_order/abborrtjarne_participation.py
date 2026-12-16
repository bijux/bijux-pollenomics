"""Describe sample-bin participation in the retained joint chronology graph."""

import argparse
from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from typing import Any

from . import abborrtjarne_prediction_sensitivity as source
from .joint_allocations import JointBlockGraph
from .joint_participation import (
    extremal_membership_participation,
    membership_participation,
)
from .joint_score_certification import source_graph_scores


def participation_input_identity(
    graph: JointBlockGraph,
    scores: list[list[tuple[Fraction, ...] | None]],
    methods: tuple[str, ...],
) -> dict[str, str]:
    """Bind the represented path population and exact ordered node scores.

    Hashes identify these serialized values only. They do not authenticate
    source measurements or establish that the graph captures all chronologies.
    """
    if (
        not methods
        or len(set(methods)) != len(methods)
        or len(scores) != len(graph.layers)
        or any(
            len(row) != len(layer)
            for row, layer in zip(scores, graph.layers, strict=True)
        )
        or any(
            cell is not None
            and (
                len(cell) != len(methods)
                or any(not isinstance(v, Fraction) for v in cell)
            )
            for row in scores
            for cell in row
        )
    ):
        raise ValueError("Participation score identities or axes differ")
    graph_content = {
        "schema": "chronology-participation-graph.v1",
        "core_id": graph._core_id,
        "samples": graph.sample_ids,
        "bins": [
            [b.bin_id, str(b.younger_cal_bp), str(b.older_cal_bp_exclusive)]
            for b in graph.bins
        ],
        "layers": [
            [
                [block.start, block.stop, block.selection.selected_sample_ids]
                for block in layer
            ]
            for layer in graph.layers
        ],
        "successors": graph.successors,
        "declared_feasible_path_count": graph.feasible_path_count,
    }

    def digest(payload: object) -> str:
        return sha256(
            json.dumps(
                payload,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()

    graph_sha256 = digest(graph_content)
    score_content = {
        "schema": "chronology-participation-scores.v1",
        "graph_sha256": graph_sha256,
        "methods": methods,
        "scores": [
            [
                None if cell is None else [[v.numerator, v.denominator] for v in cell]
                for cell in row
            ]
            for row in scores
        ],
    }
    return {"graph_sha256": graph_sha256, "scores_sha256": digest(score_content)}


def account(repository: Path) -> dict[str, Any]:
    """Rebuild pinned source inputs and count all and score-extremal paths.

    This is an exact Python dynamic program over the represented graph, not a
    Lean certificate or an assertion that the graph is physically complete.
    Source pins identify the bytes read, not their external authenticity. The
    graph and score digests describe represented content; they are not an atomic
    filesystem snapshot or proof of the inferred chronology.
    """
    graph, scores = source_graph_scores(repository)
    input_identity = participation_input_identity(graph, scores, source.METHODS)
    all_paths = membership_participation(graph)
    if all_paths and all_paths[0].total_paths != graph.feasible_path_count:
        raise ValueError("Participation path count differs from source graph")
    comparisons = []
    for left, right in combinations(range(len(source.METHODS)), 2):
        costs = tuple(
            tuple(None if row is None else row[left] - row[right] for row in layer)
            for layer in scores
        )
        minimum, minimum_rows = extremal_membership_participation(
            graph, costs, "minimum"
        )
        maximum, maximum_rows = extremal_membership_participation(
            graph, costs, "maximum"
        )
        comparisons.append(
            {
                "left_method": source.METHODS[left],
                "right_method": source.METHODS[right],
                "minimum_score": {
                    "numerator": minimum.numerator,
                    "denominator": minimum.denominator,
                },
                "maximum_score": {
                    "numerator": maximum.numerator,
                    "denominator": maximum.denominator,
                },
                "minimum": [
                    asdict(item) | {"disposition": item.disposition}
                    for item in minimum_rows
                ],
                "maximum": [
                    asdict(item) | {"disposition": item.disposition}
                    for item in maximum_rows
                ],
            }
        )
    return {
        "schema_version": "abborrtjarne-chronology-participation.v1",
        "input_identity": input_identity,
        "source_input_sha256": dict(sorted(source.INPUTS.items())),
        "score_semantics": (
            "left method minus right method; equal-bin mean taxon MAE, "
            "using frozen binary64 predictions as exact represented values"
        ),
        "scope": "represented joint graph paths; not chronology probabilities or a Lean certificate",
        "feasible": [
            asdict(item) | {"disposition": item.disposition} for item in all_paths
        ],
        "paired_score_extrema": comparisons,
    }


def main() -> None:
    """Print the retained source participation account as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(account(args.repository), sort_keys=True))


if __name__ == "__main__":
    main()
