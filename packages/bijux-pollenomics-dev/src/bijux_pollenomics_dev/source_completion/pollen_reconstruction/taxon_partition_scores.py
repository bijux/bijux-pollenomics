"""Compare pollen scores on a declared native panel and a taxon partition."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from math import fsum
from pathlib import Path

from bijux_pollenomics.analysis.lra_validation.metrics import (
    CompositionScore,
    closed_composition,
    hellinger_distance,
    score_pollen,
)

from .bokesjon_pilot.rounding_correspondence import PINS, ROOT, inspect

Partition = tuple[tuple[str, tuple[str, ...]], ...]


@dataclass(frozen=True)
class SourceIdentity:
    """Retained sample owner and captured source-account identities."""

    site_id: str
    sample_id: str
    bin_id: str
    raw_evidence_id: str
    sha256: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class PartitionScores:
    """Scores and explicitly represented inputs for both declared panels."""

    panel: tuple[str, ...]
    partition: Partition
    predicted: tuple[tuple[str, float], ...]
    observed_counts: tuple[tuple[str, int | None], ...]
    native: CompositionScore
    pooled: CompositionScore
    native_hellinger_squared: float | None
    pooled_hellinger_squared: float | None
    source: SourceIdentity | None = None


def score_partition(
    predicted: Mapping[str, float],
    observed_counts: Mapping[str, int | None],
    partition: Partition,
) -> PartitionScores:
    """Score the same represented counts and predictions on two named panels.

    The partition must be exhaustive and disjoint. Counts missing on any member
    remain missing in that group; a zero total and impossible observations retain
    the maintained scorer's statuses. Acquiring caller mappings is sequential.
    """
    raw_prediction = dict(predicted)
    counts = dict(observed_counts)
    if any(
        type(name) is not str or not name or name != name.strip()
        for name in (*raw_prediction, *counts)
    ):
        raise ValueError("Panel identities must be nonempty canonical strings")
    prediction = closed_composition(raw_prediction)
    native = score_pollen(prediction, counts)
    if type(partition) is not tuple or not partition:
        raise ValueError("A nonempty immutable partition is required")
    group_names: set[str] = set()
    assigned: set[str] = set()
    for group, members in partition:
        if (
            type(group) is not str
            or not group
            or group != group.strip()
            or group in group_names
        ):
            raise ValueError("Partition group names must be distinct canonical strings")
        if (
            type(members) is not tuple
            or not members
            or any(type(member) is not str or not member for member in members)
        ):
            raise ValueError("Every partition group requires named members")
        if len(set(members)) != len(members) or assigned.intersection(members):
            raise ValueError("Partition members must be disjoint")
        group_names.add(group)
        assigned.update(members)
    if assigned != set(prediction):
        raise ValueError("Partition must cover the native taxon axis exactly")
    pooled_prediction = {
        group: fsum(prediction[name] for name in members)
        for group, members in partition
    }
    pooled_counts: dict[str, int | None] = {}
    for group, members in partition:
        values = [counts[name] for name in members]
        pooled_counts[group] = (
            None
            if any(value is None for value in values)
            else sum(value for value in values if value is not None)
        )
    pooled = score_pollen(pooled_prediction, pooled_counts)
    native_hellinger = pooled_hellinger = None
    if native.status == "scored":
        total = native.observed_total_count
        if total is None or total <= 0:
            raise ValueError("Scored panel requires a positive count denominator")
        observed = {
            name: count / total for name, count in counts.items() if count is not None
        }
        pooled_observed = {
            name: count / total
            for name, count in pooled_counts.items()
            if count is not None
        }
        native_hellinger = hellinger_distance(prediction, observed) ** 2
        pooled_hellinger = hellinger_distance(pooled_prediction, pooled_observed) ** 2
    return PartitionScores(
        tuple(prediction),
        partition,
        tuple(prediction.items()),
        tuple(counts.items()),
        native,
        pooled,
        native_hellinger,
        pooled_hellinger,
    )


def retained_bokesjon_partition(
    repository: Path, predicted: Mapping[str, float], partition: Partition
) -> PartitionScores:
    """Score declared predictions against retained BÖKE count and owner bytes.

    The prediction is caller-supplied, not a retained reconstruction result.
    Source truth, ecological identity and grouping remain separate premises.
    """
    inspect(repository)
    base = repository / ROOT
    raw = {name: (base / name).read_bytes() for name in PINS}
    if any(sha256(raw[name]).hexdigest() != digest for name, digest in PINS.items()):
        raise ValueError("Retained Bökesjön source identity differs")
    request = json.loads(raw["request.json"])
    taxa = request["taxa"]
    sample = request["regional"]["samples"][0]
    counts = sample["counts"]
    if (
        taxa != ["Betula", "Fraxinus", "Ulmus"]
        or len(counts) != len(taxa)
        or any(type(value) is not int or value < 0 for value in counts)
    ):
        raise ValueError("Retained taxon or count axes differ")
    if any(
        type(sample.get(key)) is not str or not sample[key]
        for key in ("site_id", "sample_id", "bin_id", "raw_evidence_id")
    ):
        raise ValueError("Retained source owner differs")
    prediction = dict(predicted)
    if set(prediction) != set(taxa):
        raise ValueError("Prediction axis differs from retained taxon axis")
    ordered_prediction = {taxon: prediction[taxon] for taxon in taxa}
    result = score_partition(
        ordered_prediction, dict(zip(taxa, counts, strict=True)), partition
    )
    return replace(
        result,
        source=SourceIdentity(
            sample["site_id"],
            sample["sample_id"],
            sample["bin_id"],
            sample["raw_evidence_id"],
            tuple(sorted(PINS.items())),
        ),
    )
