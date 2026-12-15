"""Describe sample-bin participation in the retained joint chronology graph."""

import argparse
from dataclasses import asdict
from itertools import combinations
import json
from pathlib import Path
from typing import Any

from . import abborrtjarne_prediction_sensitivity as source
from .joint_participation import membership_participation
from .joint_score_certification import source_graph_scores


def account(repository: Path) -> dict[str, Any]:
    """Rebuild pinned source inputs and count all and score-extremal paths.

    This is an exact Python dynamic program over the represented graph, not a
    Lean certificate or an assertion that the graph is physically complete.
    """
    graph, scores = source_graph_scores(repository)
    all_paths = membership_participation(graph)
    if all_paths and all_paths[0].total_paths != graph.feasible_path_count:
        raise ValueError("Participation path count differs from source graph")
    comparisons = []
    for left, right in combinations(range(len(source.METHODS)), 2):
        costs = tuple(
            tuple(None if row is None else row[left] - row[right] for row in layer)
            for layer in scores
        )
        comparisons.append(
            {
                "left_method": source.METHODS[left],
                "right_method": source.METHODS[right],
                "minimum": [
                    asdict(item) | {"disposition": item.disposition}
                    for item in membership_participation(
                        graph, costs=costs, optimum="minimum"
                    )
                ],
                "maximum": [
                    asdict(item) | {"disposition": item.disposition}
                    for item in membership_participation(
                        graph, costs=costs, optimum="maximum"
                    )
                ],
            }
        )
    return {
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
