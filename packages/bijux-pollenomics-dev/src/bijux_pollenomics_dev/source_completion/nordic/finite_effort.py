"""Audit half-count smoothing on the Finnish fold's actual CLR inputs."""

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

from bijux_pollenomics.analysis.lra_validation.spatial import half_count_composition

from .prediction_scope import (
    TAXA,
    prepared_input,
    profiles_for_bin,
    validate_country_predictions,
)


@dataclass(frozen=True, slots=True)
class HalfCountInput:
    """Exact count effort, prior mixture weight and compositional movement."""

    taxa: int
    effort: int
    prior_mass: Fraction
    total_variation: Fraction
    unreported_zero_cells: int


def half_count_input(counts: Mapping[str, int]) -> HalfCountInput:
    """Check that the maintained input is a mixture with a uniform composition.

    The weight of the uniform component is K/(2*N+K) for K taxa and N
    observed grains. The total variation is that weight times the distance
    between the observed composition and the uniform composition.
    """
    represented = half_count_composition(counts)
    k, n = len(counts), sum(counts.values())
    prior = Fraction(k, 2 * n + k)
    differences: list[Fraction] = []
    for taxon, count in counts.items():
        observed = Fraction(count, n)
        adjusted = Fraction(2 * count + 1, 2 * n + k)
        if adjusted != (1 - prior) * observed + prior / k or not isclose(
            represented[taxon], float(adjusted), rel_tol=8e-16, abs_tol=0
        ):
            raise ValueError("Maintained CLR input differs from its half-count law")
        differences.append(abs(adjusted - observed))
    return HalfCountInput(
        k,
        n,
        prior,
        sum(differences, Fraction()) / 2,
        sum(value == 0 for value in counts.values()),
    )


@dataclass(frozen=True, slots=True)
class FinnishFiniteEffort:
    """Source-keyed training inputs and a checked target-to-training relation."""

    targets: dict[tuple[str, int], tuple[str, ...]]
    training: dict[tuple[str, int], HalfCountInput]
    prepared_sha256: dict[str, str]
    prediction_sha256: str


def replay_finnish_inputs(workdir: Path) -> FinnishFiniteEffort:
    """Reopen the prepared fold and audit every distinct represented training cell."""
    manifest = json.loads((workdir / "input-manifest.json").read_bytes())
    country = "FI"
    training_path = f"inputs/training-{country}.json"
    metadata_path = f"inputs/metadata-{country}.json"
    if (
        manifest["taxon_axis"] != list(TAXA)
        or manifest["target_outcomes_in_prediction_inputs"] is not False
    ):
        raise ValueError("The prepared response axis or predictor input roles differ")
    profiles = prepared_input(workdir, manifest, training_path)
    metadata = prepared_input(workdir, manifest, metadata_path)
    prediction = (workdir / f"predictions-{country}.json").read_bytes()
    payload = json.loads(prediction)
    validate_country_predictions(payload, country, metadata, profiles)
    rows = {
        (row["target_site_id"], row["bin_id"]): tuple(row["training_group_ids"])
        for row in payload["predictions"]
        if row["method"] == "clr_rbf_ridge"
    }
    training = {}
    for bin_id in sorted({bin_id for _, bin_id in rows}):
        for profile in profiles_for_bin(profiles, str(bin_id)).values():
            cell = profile["bins"][str(bin_id)]
            counts = cell["counts"]
            if set(counts) != set(TAXA) or profile["country"] == country:
                raise ValueError("Training source country or count axis differs")
            key = (profile["group_id"], bin_id)
            result = half_count_input(counts)
            if key in training or result.effort != cell["closed_nisp"]:
                raise ValueError("Training cell ownership or effort differs")
            training[key] = result
    if not rows or set(training) != {
        (group, bin_id) for (_, bin_id), groups in rows.items() for group in groups
    }:
        raise ValueError("Training cells and represented CLR operand keys differ")
    return FinnishFiniteEffort(
        rows,
        training,
        {
            path: manifest["prepared_file_sha256"][path]
            for path in (training_path, metadata_path)
        },
        sha256(prediction).hexdigest(),
    )
