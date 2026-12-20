"""Qualify finite pollen-count loss targets on retained, exposed inputs."""

from __future__ import annotations

import csv
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import io
import json
from math import comb
from pathlib import Path
from typing import Any

from bijux_pollenomics_dev.source_completion.pollen_age_support import (
    abborrtjarne_membership as ledger,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order import (
    abborrtjarne_prediction_sensitivity as source,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.joint_allocations import (
    joint_block_graph,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.joint_membership import (
    AgeBin,
)

SWEDISH = Path(
    "docs/report/pollen-reconstruction/swedish-direct-pollen/predictions-scored.csv"
)
SWEDISH_SHA256 = "b5d10daa3884e21981625b037c23b4357c58af09892bdd42ee34ac6b2f4b5665"
COHORT = SWEDISH.parent / "cohort.csv"
COHORT_SHA256 = "f37cd64cfe3799a92d5492a558e58b4ce81888e25dcf53025ca94df301e65349"
COLUMNS = (
    "candidate_id",
    "target_dataset_id",
    "target_site_id",
    "bin_id",
    "taxon",
    "observed_count",
    "predicted_fraction",
    "target_outcome_opened_after_saved_prediction",
)
COMPETITORS = ("training_mean", "inverse_distance_squared", "clr_rbf_ridge")


def expected_binary_count_mae(
    n: int, probability: Fraction, forecast: Fraction
) -> Fraction:
    """Evaluate finite binomial count-fraction absolute loss exactly."""
    if type(n) is not int or n <= 0:
        raise ValueError("A positive integer count effort is required")
    if not isinstance(probability, Fraction) or not isinstance(forecast, Fraction):
        raise ValueError("Exact rational probabilities are required")
    if not 0 <= probability <= 1 or not 0 <= forecast <= 1:
        raise ValueError("Probabilities must be in [0, 1]")
    return sum(
        (
            Fraction(comb(n, k))
            * probability**k
            * (1 - probability) ** (n - k)
            * abs(forecast - Fraction(k, n))
            for k in range(n + 1)
        ),
        Fraction(),
    )


def expected_binary_brier(probability: Fraction, forecast: Fraction) -> Fraction:
    """Evaluate binary Brier loss for one draw, as a separate scoring rule."""
    if not isinstance(probability, Fraction) or not isinstance(forecast, Fraction):
        raise ValueError("Exact rational probabilities are required")
    if not 0 <= probability <= 1 or not 0 <= forecast <= 1:
        raise ValueError("Probabilities must be in [0, 1]")
    return probability * (1 - forecast) ** 2 + (1 - probability) * forecast**2


def _verified(path: Path, expected: str) -> bytes:
    payload = path.read_bytes()
    if sha256(payload).hexdigest() != expected:
        raise ValueError(f"Retained input identity differs: {path}")
    return payload


def support_counts(payload: bytes, cohort: bytes) -> dict[str, dict[str, int]]:
    """Count positive observations with zero probability in one admitted table."""
    roster = list(csv.DictReader(io.StringIO(cohort.decode("utf-8"), newline="")))
    identities = {(row["neotoma_dataset_id"], row["neotoma_site_id"]) for row in roster}
    if (
        len(roster) != 3
        or len(identities) != len(roster)
        or len({row["neotoma_dataset_id"] for row in roster}) != len(roster)
    ):
        raise ValueError("Three distinct source dataset/site identities are required")
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8"), newline=""))
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError("The retained Swedish scored-table columns differ")
    groups: dict[str, dict[tuple[str, str, str], dict[str, tuple[int, Decimal]]]] = {}
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("Malformed scored-table row")
        candidate = row["candidate_id"]
        if (
            candidate not in source.METHODS
            or row["target_outcome_opened_after_saved_prediction"] != "True"
        ):
            raise ValueError("Unsupported method or prediction/observation order")
        if not row["observed_count"].isdigit():
            raise ValueError("Observed counts must be nonnegative integers")
        count = int(row["observed_count"])
        probability = Decimal(row["predicted_fraction"])
        if not probability.is_finite() or not 0 <= probability <= 1:
            raise ValueError("A finite probability in [0, 1] is required")
        if (row["target_dataset_id"], row["target_site_id"]) not in identities:
            raise ValueError(
                "The target dataset/site pair differs from the source cohort"
            )
        key = (row["target_dataset_id"], row["target_site_id"], row["bin_id"])
        taxa = groups.setdefault(candidate, {}).setdefault(key, {})
        if row["taxon"] in taxa:
            raise ValueError("Duplicate target, method and taxon")
        taxa[row["taxon"]] = (count, probability)
    if set(groups) != set(source.METHODS):
        raise ValueError("The retained four-method roster is required")
    targets = set(groups["nearest_site"])
    if len(targets) != 39 or any(set(x) != targets for x in groups.values()):
        raise ValueError("The same 39 retained targets are required for every method")
    result = {}
    for candidate, targets_by_key in groups.items():
        affected: set[tuple[str, str, str]] = set()
        cells = grains = 0
        for key, values in targets_by_key.items():
            if set(values) != set(source.TAXA):
                raise ValueError("The closed 16-taxon axis differs")
            if any(
                values[t][0] != groups["nearest_site"][key][t][0] for t in source.TAXA
            ):
                raise ValueError("Observed target counts differ across methods")
            if not sum(values[t][0] for t in source.TAXA):
                raise ValueError("A positive observed count is required")
            for count, probability in values.values():
                if count > 0 and probability == 0:
                    affected.add(key)
                    cells += 1
                    grains += count
        result[candidate] = {
            "positive_count_zero_prediction_cells": cells,
            "affected_targets": len(affected),
            "affected_grains": grains,
        }
    return result


def term_removal(contents: dict[Path, bytes]) -> dict[str, Any]:
    """Find exact conditional loss margins on a shared ordered chronology."""
    rows, samples = source._support(contents[ledger.SUPPORT])
    counts = source._native_counts(source._json(contents[source.RAW]), rows)
    predictions, _ = source._predictions(
        source._json(contents[source.PREDICTIONS]),
        source._json(contents[ledger.CONFIG]),
    )
    bins = tuple(
        AgeBin(str(b), Decimal(b * 500), Decimal((b + 1) * 500)) for b in source.BINS
    )
    graph = joint_block_graph(samples, bins, core_id=source.CORE)
    layers: list[list[dict[str, tuple[Fraction, ...]] | None]] = []
    for b, blocks in zip(source.BINS, graph.layers, strict=True):
        layer: list[dict[str, tuple[Fraction, ...]] | None] = []
        for block in blocks:
            pooled = tuple(
                sum(counts[s][i] for s in block.selection.selected_sample_ids)
                for i in range(len(source.TAXA))
            )
            total = sum(pooled)
            if total <= 0:
                layer.append(None)
                continue
            observed = tuple(Fraction(n, total) for n in pooled)
            nearest = tuple(
                Fraction.from_float(p) for p in predictions[b]["nearest_site"]
            )
            layer.append(
                {
                    method: tuple(
                        abs(Fraction.from_float(p) - o) - abs(n - o)
                        for p, n, o in zip(
                            predictions[b][method], nearest, observed, strict=True
                        )
                    )
                    for method in COMPETITORS
                }
            )
        layers.append(layer)

    path_counts = {i: 1 for i, row in enumerate(layers[0]) if row is not None}
    for k in range(1, len(bins)):
        next_counts: dict[int, int] = {}
        for prior, count in path_counts.items():
            for index in graph.successors[k - 1][prior]:
                if layers[k][index] is not None:
                    next_counts[index] = next_counts.get(index, 0) + count
        path_counts = next_counts
    scored_paths = sum(path_counts.values())

    def minimum(
        method: str, omitted: frozenset[int]
    ) -> tuple[Fraction, tuple[int, ...]]:
        previous: dict[int, tuple[Fraction, tuple[int, ...]]] = {}
        for i, row in enumerate(layers[0]):
            if row is not None:
                previous[i] = (
                    sum(
                        (
                            value
                            for j, value in enumerate(row[method])
                            if j not in omitted
                        ),
                        Fraction(),
                    ),
                    (i,),
                )
        for k in range(1, len(bins)):
            current: dict[int, tuple[Fraction, tuple[int, ...]]] = {}
            for prior, (value, path) in previous.items():
                for index in graph.successors[k - 1][prior]:
                    row = layers[k][index]
                    if row is None:
                        continue
                    margin = value + sum(
                        (v for j, v in enumerate(row[method]) if j not in omitted),
                        Fraction(),
                    )
                    candidate = (margin, (*path, index))
                    if index not in current or candidate < current[index]:
                        current[index] = candidate
            previous = current
        if not previous:
            raise ValueError("No shared chronology with positive count in every bin")
        value, path = min(previous.values())
        if not graph.witness(path).attainable:
            raise ValueError("The minimizing chronology is not feasible")
        return value / (len(bins) * (len(source.TAXA) - len(omitted))), path

    single: list[dict[str, Any]] = []
    for method in COMPETITORS:
        for i, taxon in enumerate(source.TAXA):
            value, path = minimum(method, frozenset({i}))
            single.append(
                {
                    "competitor": method,
                    "omitted_taxon": taxon,
                    "numerator": value.numerator,
                    "denominator": value.denominator,
                    "path": list(path),
                }
            )
    omitted = frozenset({source.TAXA.index("Alnus"), source.TAXA.index("Betula")})
    value, path = minimum("clr_rbf_ridge", omitted)
    witness_margins: dict[str, dict[str, int]] = {}
    for method in COMPETITORS:
        witness_sum = Fraction()
        for k, index in enumerate(path):
            row = layers[k][index]
            if row is None:
                raise ValueError("Witness contains a zero-count block")
            witness_sum += sum(
                (v for i, v in enumerate(row[method]) if i not in omitted), Fraction()
            )
        margin = witness_sum / (len(bins) * (len(source.TAXA) - len(omitted)))
        witness_margins[method] = {
            "numerator": margin.numerator,
            "denominator": margin.denominator,
        }
    return {
        "feasible_paths": graph.feasible_path_count,
        "scored_positive_count_paths": scored_paths,
        "zero_count_refused_paths": graph.feasible_path_count - scored_paths,
        "single_taxon_minima": single,
        "all_single_minima_positive": all(row["numerator"] > 0 for row in single),
        "omit_alnus_betula": {
            "ridge_minus_nearest": {
                "numerator": value.numerator,
                "denominator": value.denominator,
            },
            "path": list(path),
            "competitor_minus_nearest_at_path": witness_margins,
        },
    }


def run(repository: Path) -> dict[str, Any]:
    """Bind each represented calculation to its unchanged retained input bytes."""
    root = repository.resolve(strict=True)
    contents = {p: _verified(root / p, digest) for p, digest in source.INPUTS.items()}
    swedish = _verified(root / SWEDISH, SWEDISH_SHA256)
    cohort = _verified(root / COHORT, COHORT_SHA256)
    return {
        "scope": "Represented binary64 predictions treated exactly; same ordered chronology and positive-count bins; omitted score terms are not reclosed. Exposed development inputs, not scientific validation.",
        "inputs": {str(p): sha256(v).hexdigest() for p, v in contents.items()}
        | {
            str(SWEDISH): sha256(swedish).hexdigest(),
            str(COHORT): sha256(cohort).hexdigest(),
        },
        "swedish_zero_support": support_counts(swedish, cohort),
        "shared_chronology": term_removal(contents),
    }


def main() -> None:
    """Write the exact source-bound result to standard output."""
    print(json.dumps(run(Path.cwd()), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
