"""Exact conditional grouped-response bounds and fixed-response choices."""

from __future__ import annotations

import csv
from dataclasses import dataclass, replace
from fractions import Fraction
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from .bokesjon_pilot.rounding_correspondence import PINS, ROOT, inspect


@dataclass(frozen=True)
class SourceIdentity:
    """Retained request owner and the exact source-account byte identities."""

    site_id: str
    sample_id: str
    bin_id: str
    raw_evidence_id: str
    sha256: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class GroupBounds:
    """Represented group owners, attaining bounds and two declared loss choices."""

    members: tuple[str, ...]
    count: Fraction
    outside_mass: Fraction
    minimum_mass: Fraction
    maximum_mass: Fraction
    minimum_share: Fraction
    maximum_share: Fraction
    minimum_mass_witnesses: tuple[str, ...]
    maximum_mass_witnesses: tuple[str, ...]
    absolute_loss_response: Fraction | None
    absolute_loss_worst: Fraction | None
    relative_loss_response: Fraction | None
    relative_loss_worst: Fraction | None
    source: SourceIdentity | None = None


def group_bounds(
    members: tuple[str, ...],
    responses: tuple[Fraction, ...],
    count: Fraction,
    outside_mass: Fraction,
) -> GroupBounds:
    """Bound closed group share over a full simplex of unknown compositions.

    Responses are represented positive PPE-times-deposition denominators.
    Fixed-response choices minimize respectively worst absolute unclosed-mass
    error and worst relative unclosed-mass error over that same simplex.
    """
    if (
        type(members) is not tuple
        or type(responses) is not tuple
        or not members
        or len(members) != len(responses)
    ):
        raise ValueError("A nonempty group requires one response per member")
    if any(type(name) is not str or not name.strip() for name in members) or len(
        set(members)
    ) != len(members):
        raise ValueError("Group member identities must be distinct nonempty strings")
    if any(type(value) is not Fraction for value in (*responses, count, outside_mass)):
        raise TypeError("Counts and responses must be exact fractions")
    if any(value <= 0 for value in responses) or count < 0 or outside_mass < 0:
        raise ValueError("Responses must be positive and masses nonnegative")
    if count == 0 and outside_mass == 0:
        raise ValueError("A zero total corrected mass has no closed share")
    minimum_response, maximum_response = min(responses), max(responses)
    lower_mass, upper_mass = count / maximum_response, count / minimum_response
    minimum_share = lower_mass / (outside_mass + lower_mass)
    maximum_share = upper_mass / (outside_mass + upper_mass)
    lower_owners = tuple(
        name
        for name, response in zip(members, responses, strict=True)
        if response == maximum_response
    )
    upper_owners = tuple(
        name
        for name, response in zip(members, responses, strict=True)
        if response == minimum_response
    )
    if count == 0:
        lower_owners = upper_owners = members
        return GroupBounds(
            members,
            count,
            outside_mass,
            lower_mass,
            upper_mass,
            minimum_share,
            maximum_share,
            lower_owners,
            upper_owners,
            None,
            None,
            None,
            None,
        )
    inverse_low, inverse_high = 1 / maximum_response, 1 / minimum_response
    return GroupBounds(
        members,
        count,
        outside_mass,
        lower_mass,
        upper_mass,
        minimum_share,
        maximum_share,
        lower_owners,
        upper_owners,
        2 / (inverse_low + inverse_high),
        count * (inverse_high - inverse_low) / 2,
        (minimum_response + maximum_response) / 2,
        (inverse_high - inverse_low) / (inverse_low + inverse_high),
    )


def retained_bokesjon_bounds(repository: Path, members: tuple[str, ...]) -> GroupBounds:
    """Evaluate a caller-declared hypothetical grouping from retained BÖKE bytes.

    Exact source bytes and named axes are checked; scientific validity and group
    membership remain caller premises. No historical grouping is inferred.
    """
    inspect(repository)
    base = repository / ROOT
    raw = {name: (base / name).read_bytes() for name in PINS}
    if any(sha256(raw[name]).hexdigest() != digest for name, digest in PINS.items()):
        raise ValueError("Retained Bökesjön source identity differs")
    request = json.loads(raw["request.json"])
    taxa = request["taxa"]
    parameters = request["parameters"]
    sample = request["regional"]["samples"][0]
    counts = sample["counts"]
    factors = list(
        csv.DictReader(
            StringIO(raw["numerical/deposition_factors.csv"].decode("utf-8"))
        )
    )
    if (
        taxa != ["Betula", "Fraxinus", "Ulmus"]
        or [item["taxon"] for item in parameters] != taxa
        or [item["index"] for item in factors] != taxa
        or len(counts) != len(taxa)
        or any(type(value) is not int or value < 0 for value in counts)
        or any(
            type(sample.get(key)) is not str or not sample[key]
            for key in ("site_id", "sample_id", "bin_id", "raw_evidence_id")
        )
    ):
        raise ValueError("Retained taxon or count axes differ")
    if (
        not members
        or len(set(members)) != len(members)
        or any(name not in taxa for name in members)
    ):
        raise ValueError("Group members must be distinct retained taxon names")
    responses = tuple(
        Fraction.from_float(float(item["ppe"]))
        * Fraction.from_float(float(factor["K"]))
        for item, factor in zip(parameters, factors, strict=True)
    )
    indices = [taxa.index(name) for name in members]
    outside = sum(
        (
            Fraction(count) / response
            for i, (count, response) in enumerate(zip(counts, responses, strict=True))
            if i not in indices
        ),
        Fraction(),
    )
    result = group_bounds(
        members,
        tuple(responses[i] for i in indices),
        sum((Fraction(counts[i]) for i in indices), Fraction()),
        outside,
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
