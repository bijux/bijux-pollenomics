"""Certify frozen Abborrtjärnen paired-score bounds on its joint graph."""

from dataclasses import dataclass, replace
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from pathlib import Path

from bijux_pollenomics_dev.lra_validation.chronology_path_count import (
    checked_path_count_with_identity,
)
from bijux_pollenomics_dev.lra_validation.chronology_score import (
    CertifiedScoreBounds,
    certified_layered_bounds,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support import (
    abborrtjarne_membership as ledger,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order import (
    abborrtjarne_prediction_sensitivity as source,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.joint_allocations import (
    JointBlockGraph,
    joint_block_graph,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.joint_membership import (
    AgeBin,
)


@dataclass(frozen=True, slots=True)
class PairedCertificate:
    """Conditional left-minus-right range with attainable shared chronologies."""

    left_method: str
    right_method: str
    bounds: CertifiedScoreBounds
    lower_samples: tuple[tuple[str, ...], ...]
    upper_samples: tuple[tuple[str, ...], ...]


def source_graph_scores(
    repository: Path,
) -> tuple[JointBlockGraph, list[list[tuple[Fraction, ...] | None]]]:
    """Rebuild the pinned joint graph and exact per-node method scores."""
    inputs = {}
    for input_path, digest in source.INPUTS.items():
        raw = (repository / input_path).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"Source identity differs: {input_path}")
        inputs[input_path] = raw
    rows, samples = source._support(inputs[ledger.SUPPORT])
    counts = source._native_counts(source._json(inputs[source.RAW]), rows)
    predictions, _ = source._predictions(
        source._json(inputs[source.PREDICTIONS]), source._json(inputs[ledger.CONFIG])
    )
    bins = tuple(
        AgeBin(str(b), Decimal(b * 500), Decimal((b + 1) * 500)) for b in source.BINS
    )
    graph = joint_block_graph(samples, bins, core_id=source.CORE)
    scores: list[list[tuple[Fraction, ...] | None]] = []
    for bin_id, layer in zip(source.BINS, graph.layers, strict=True):
        layer_scores: list[tuple[Fraction, ...] | None] = []
        for block in layer:
            totals = tuple(
                sum(counts[s][i] for s in block.selection.selected_sample_ids)
                for i in range(len(source.TAXA))
            )
            total = sum(totals)
            if total == 0:
                layer_scores.append(None)
                continue
            layer_scores.append(
                tuple(
                    sum(
                        (
                            abs(Fraction.from_float(p) - Fraction(n, total))
                            for p, n in zip(
                                predictions[bin_id][method], totals, strict=True
                            )
                        ),
                        Fraction(),
                    )
                    / len(source.TAXA)
                    / len(source.BINS)
                    for method in source.METHODS
                )
            )
        scores.append(layer_scores)
    return graph, scores


def certify_abborrtjarne(
    repository: Path,
    checker: Path,
    *,
    count_checker: Path | None = None,
    ranking_checker: Path | None = None,
    trace_checker: Path | None = None,
) -> tuple[PairedCertificate, ...]:
    """Rebuild source graph and verify all six paired exact-score certificates.

    The fixed binary64 predictions are interpreted exactly. Source decoding,
    graph completeness and integer embedding are not Lean-proved. The optional
    count checker verifies the represented graph count separately. The optional
    ranking checker proves strict order on every represented scored path.
    """
    graph, scores = source_graph_scores(repository)
    certified_count = None
    if count_checker is not None:
        admitted = tuple(tuple(row is not None for row in layer) for layer in scores)
        certified_count = checked_path_count_with_identity(
            admitted, graph.successors, count_checker
        )
    result = []
    for left, right in combinations(range(len(source.METHODS)), 2):
        costs = tuple(
            tuple(None if row is None else row[left] - row[right] for row in layer)
            for layer in scores
        )
        bounds = certified_layered_bounds(
            costs,
            graph.successors,
            checker,
            ranking_checker=ranking_checker,
            trace_checker=trace_checker,
        )
        if certified_count is not None:
            if (
                bounds.path_count != certified_count.total
                or bounds.graph != certified_count.graph
            ):
                raise ValueError(
                    "Certified path count or graph differs from score graph"
                )
            bounds = replace(bounds, path_count_certified=True)
        witnesses = []
        for path in (bounds.lower_path, bounds.upper_path):
            if not graph.witness(path).attainable:
                raise ValueError("Chronology witness is not attainable")
            witnesses.append(
                tuple(
                    graph.layers[k][index].selection.selected_sample_ids
                    for k, index in enumerate(path)
                )
            )
        result.append(
            PairedCertificate(
                source.METHODS[left],
                source.METHODS[right],
                bounds,
                witnesses[0],
                witnesses[1],
            )
        )
    return tuple(result)


def main() -> None:
    """Print conditional source-bound score ranges and their witness samples."""
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--count-checker", type=Path)
    parser.add_argument("--ranking-checker", type=Path)
    parser.add_argument("--trace-checker", type=Path)
    args = parser.parse_args()
    certificates = certify_abborrtjarne(
        args.repository.resolve(),
        args.checker.resolve(),
        count_checker=args.count_checker.resolve() if args.count_checker else None,
        ranking_checker=args.ranking_checker.resolve()
        if args.ranking_checker
        else None,
        trace_checker=args.trace_checker.resolve() if args.trace_checker else None,
    )

    def fraction(value: Fraction) -> dict[str, int]:
        return {"numerator": value.numerator, "denominator": value.denominator}

    print(
        json.dumps(
            {
                "source_inputs_sha256": {
                    str(path): digest for path, digest in source.INPUTS.items()
                },
                "comparisons": [
                    {
                        "left_method": item.left_method,
                        "right_method": item.right_method,
                        "minimum": fraction(item.bounds.minimum),
                        "maximum": fraction(item.bounds.maximum),
                        "minimum_samples": item.lower_samples,
                        "maximum_samples": item.upper_samples,
                        "scored_path_count": item.bounds.path_count,
                        "path_count_certified": item.bounds.path_count_certified,
                        "strict_order": item.bounds.strict_order,
                        "trace_certified": item.bounds.trace_certified,
                    }
                    for item in certificates
                ],
                "limitations": "Conditional on represented chronology and fixed predictions. Source parsing, graph construction and score conversion are not Lean-proved. The path count is checked only when the count checker is selected; this is not a probability or chronology posterior.",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
