"""Bind declared owner resampling to the maintained BÖKE pooled consumer."""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import platform
from typing import Any

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_contributions,
    sample_weighting,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

from .finite import Core, Member, clumped_counts, finite_bootstrap, seeded_draws


def _adjusted(
    counts: tuple[int, int], factors: list[float], ppe: list[float]
) -> Fraction:
    components = [
        Fraction(counts[index])
        / Fraction.from_float(factors[index])
        / Fraction.from_float(ppe[index])
        for index in range(2)
    ]
    return components[0] / sum(components, Fraction())


def run_bokesjon(
    repository: Path,
    output: Path,
    *,
    seed: int,
    replicates: int,
    owner_weights: tuple[tuple[str, Fraction], ...] | None = None,
) -> dict[str, Any]:
    """Run the actual pooled product and a separately declared finite law.

    The retained source contains three owners in one identified collection unit.
    Treating that unit as a physical block is a declared premise, not an
    independently established link to physical coring sections. Seeded draws
    are hypothetical and their population is not a multisite sample.
    """
    source = sample_weighting.run(repository, output, owner_resampling=True)
    raw = (repository / sample_weighting.REQUEST).read_bytes()
    if sha256(raw).hexdigest() != sample_weighting.REQUEST_SHA256:
        raise ValueError("Source request identity changed")
    request = json.loads(raw)
    ppe = [
        float(
            next(row["ppe"] for row in request["parameters"] if row["taxon"] == taxon)
        )
        for taxon in ("Betula", "Ulmus")
    ]
    factors = source["deposition_factors"]
    if sample_contributions.SOURCES["BOKE"][3:5] != (54001, 39241):
        raise ValueError("Source dataset or physical core identity differs")
    owners = tuple(str(value) for value in source["source_sample_ids"])
    counts = tuple(tuple(row) for row in source["source_panel_counts"])
    if len(owners) != 3 or len(counts) != 3:
        raise ValueError("Source owner roster differs")
    core = Core(
        "neotoma:collection-unit:39241",
        tuple(Member(owner, row) for owner, row in zip(owners, counts, strict=True)),
    )
    weights = tuple((owner, Fraction(1, 3)) for owner in owners)
    exact = finite_bootstrap((core,), unit="sample_owner", weights=weights, draws=3)
    expected = sum(
        (row.probability * _adjusted(row.counts, factors, ppe) for row in exact),
        Fraction(),
    )
    if expected * 100 != Fraction(
        source["owner_resampling"]["expected_betula_percent"]
    ):
        raise ValueError("Uniform owner baseline differs from retained consumer")
    selected_weights = weights if owner_weights is None else owner_weights
    selected_law = finite_bootstrap(
        (core,), unit="sample_owner", weights=selected_weights, draws=3
    )
    selected_expected = sum(
        (row.probability * _adjusted(row.counts, factors, ppe) for row in selected_law),
        Fraction(),
    )
    selected = seeded_draws(
        (core,),
        unit="sample_owner",
        weights=selected_weights,
        draws=3,
        replicates=replicates,
        seed=seed,
    )
    by_owner = {member.owner: member.counts for member in core.members}
    draws = []
    for owners_drawn in selected:
        pooled = (
            sum(by_owner[owner][0] for owner in owners_drawn),
            sum(by_owner[owner][1] for owner in owners_drawn),
        )
        reference = _adjusted(pooled, factors, ppe)
        actual = reveals_cover(pooled, ppe, factors, round_digits=None)
        if len(actual) != 2 or any(
            not isfinite(float(observed))
            or abs(float(observed) - float(target)) > 1e-10
            for observed, target in zip(
                actual, (100 * reference, 100 * (1 - reference)), strict=True
            )
        ):
            raise ValueError("Pooled draw differs from the maintained REVEALS consumer")
        draws.append(
            {
                "sample_owners": owners_drawn,
                "pooled_counts": pooled,
                "exact_first_fraction": str(reference),
            }
        )
    return {
        "source_sha256": source["source_sha256"],
        "protocol_sha256": sample_contributions.PROTOCOL_SHA256,
        "request_sha256": source["request_sha256"],
        "product_manifests": source["products"],
        "population": core,
        "probabilities": selected_weights,
        "deposition_binary64": tuple(value.hex() for value in factors),
        "ppe_binary64": tuple(value.hex() for value in ppe),
        "clumped_owner_examples": tuple(
            clumped_counts(
                owner=member.owner,
                probability=Fraction(member.counts[0], sum(member.counts)),
                groups=2,
                grains_per_group=2,
            )
            for member in core.members
        ),
        "core_block_outcomes": finite_bootstrap(
            (core,),
            unit="physical_core",
            weights=((core.identity, Fraction(1)),),
            draws=1,
        ),
        "unit": "sample_owner",
        "draws_per_replicate": 3,
        "seed": seed,
        "rng": "python.random.Random.randrange",
        "python_implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
        "draws": tuple(draws),
        "exact_uniform_adjusted_fraction": str(expected),
        "exact_declared_adjusted_fraction": str(selected_expected),
        "scope": "One source collection unit is treated as a physical block by premise; links to physical coring sections are unresolved. No multisite or field sampling law is established.",
    }
