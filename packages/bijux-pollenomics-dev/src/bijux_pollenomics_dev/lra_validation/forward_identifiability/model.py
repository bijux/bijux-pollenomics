"""Exact homogeneous deposition maps and conditional inverse witnesses."""

from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction


@dataclass(frozen=True)
class ForwardProfile:
    """Named represented deposition inputs; source correctness is external."""

    taxa: tuple[str, ...]
    rings: tuple[str, ...]
    regional: tuple[Fraction, ...]
    ppe: tuple[Fraction, ...]
    kernels: tuple[tuple[Fraction, ...], ...]
    terrestrial: tuple[Fraction, ...]


@dataclass(frozen=True)
class NamedComposition:
    """Exact represented values explicitly bound to an ordered taxon axis."""

    taxa: tuple[str, ...]
    values: tuple[Fraction, ...]


@dataclass(frozen=True)
class ForwardWitness:
    """A represented profile, cover, response and pollen bound together."""

    profile: ForwardProfile
    cover: NamedComposition
    response: tuple[Fraction, ...]
    pollen: NamedComposition


def _validate(profile: ForwardProfile) -> None:
    if (
        type(profile) is not ForwardProfile
        or type(profile.taxa) is not tuple
        or not 2 <= len(profile.taxa) <= 32
        or any(type(x) is not str or not x or x != x.strip() for x in profile.taxa)
        or len(set(profile.taxa)) != len(profile.taxa)
    ):
        raise ValueError("Require 2–32 distinct named taxa")
    n = len(profile.taxa)
    if (
        type(profile.regional) is not tuple
        or type(profile.ppe) is not tuple
        or len(profile.regional) != n
        or len(profile.ppe) != n
        or type(profile.kernels) is not tuple
        or type(profile.rings) is not tuple
        or len(profile.rings) != len(profile.kernels)
        or any(
            type(name) is not str or not name or name != name.strip()
            for name in profile.rings
        )
        or len(set(profile.rings)) != len(profile.rings)
        or type(profile.terrestrial) is not tuple
        or not 1 <= len(profile.kernels) <= 16
        or len(profile.kernels) != len(profile.terrestrial)
    ):
        raise ValueError("Forward input axes differ")
    if any(type(row) is not tuple or len(row) != n for row in profile.kernels):
        raise ValueError("Kernel taxon axis differs")
    scalars = (
        *profile.regional,
        *profile.ppe,
        *profile.terrestrial,
        *(x for row in profile.kernels for x in row),
    )
    if any(
        type(x) is not Fraction
        or x < 0
        or max(x.numerator.bit_length(), x.denominator.bit_length()) > 128
        for x in scalars
    ):
        raise ValueError("Require bounded nonnegative exact forward inputs")
    if any(x <= 0 for x in profile.ppe) or any(x > 1 for x in profile.terrestrial):
        raise ValueError("PPE must be positive and terrestrial fractions at most one")


def coefficients(profile: ForwardProfile) -> tuple[Fraction, ...]:
    """Capture the fixed per-taxon PPE-weighted represented kernel response."""
    _validate(profile)
    return tuple(
        profile.ppe[i]
        * sum(
            (
                row[i] * f
                for row, f in zip(profile.kernels, profile.terrestrial, strict=True)
            ),
            Fraction(),
        )
        for i in range(len(profile.taxa))
    )


def _simplex(values: tuple[Fraction, ...], n: int) -> None:
    if (
        type(values) is not tuple
        or len(values) != n
        or any(type(x) is not Fraction or x < 0 for x in values)
        or sum(values, Fraction()) != 1
    ):
        raise ValueError(
            "Require a complete nonnegative exact simplex on the named axis"
        )


def forward(profile: ForwardProfile, cover: NamedComposition) -> NamedComposition:
    """Normalize the represented nonnegative regional-plus-local masses."""
    response = coefficients(profile)
    if type(cover) is not NamedComposition or cover.taxa != profile.taxa:
        raise ValueError("Cover taxon axis differs")
    _simplex(cover.values, len(response))
    masses = tuple(
        b + a * x
        for b, a, x in zip(profile.regional, response, cover.values, strict=True)
    )
    total = sum(masses, Fraction())
    if total <= 0:
        raise ValueError("Forward total deposition must be positive")
    return NamedComposition(profile.taxa, tuple(value / total for value in masses))


def capture_forward(profile: ForwardProfile, cover: NamedComposition) -> ForwardWitness:
    """Bind the represented named inputs and coefficients to one output."""
    return ForwardWitness(
        profile, cover, coefficients(profile), forward(profile, cover)
    )


def verify_forward(profile: ForwardProfile, witness: ForwardWitness) -> None:
    """Refuse changed axes, profile, coefficients, cover or pollen output."""
    if type(witness) is not ForwardWitness or profile != witness.profile:
        raise ValueError("Forward witness profile identity differs")
    if (
        coefficients(profile) != witness.response
        or forward(profile, witness.cover) != witness.pollen
    ):
        raise ValueError("Forward witness values differ")


def invert(profile: ForwardProfile, pollen: NamedComposition) -> NamedComposition:
    """Invert fixed coefficients when all are positive or one zero is anchored.

    A single zero is anchored only when its regional deposition is positive.
    Other supports may or may not be identifiable and are not decided here.
    """
    response = coefficients(profile)
    if type(pollen) is not NamedComposition or pollen.taxa != profile.taxa:
        raise ValueError("Pollen taxon axis differs")
    _simplex(pollen.values, len(response))
    values = pollen.values
    zero = [i for i, value in enumerate(response) if value == 0]
    if not zero:
        denominator = sum(
            (y / a for y, a in zip(values, response, strict=True)), Fraction()
        )
        if denominator <= 0:
            raise ValueError("Observed support has no positive response")
        total = (
            1
            + sum(
                (b / a for b, a in zip(profile.regional, response, strict=True)),
                Fraction(),
            )
        ) / denominator
        cover = tuple(
            (total * y - b) / a
            for y, b, a in zip(values, profile.regional, response, strict=True)
        )
    elif len(zero) == 1 and profile.regional[zero[0]] > 0 and values[zero[0]] > 0:
        hidden = zero[0]
        total = profile.regional[hidden] / values[hidden]
        active = tuple(
            (total * y - b) / a if a else Fraction()
            for y, b, a in zip(values, profile.regional, response, strict=True)
        )
        cover = tuple(
            1 - sum(active, Fraction()) if i == hidden else x
            for i, x in enumerate(active)
        )
    else:
        raise ValueError(
            "This coefficient and background support is not covered by the inverse"
        )
    _simplex(cover, len(response))
    named = NamedComposition(profile.taxa, cover)
    if forward(profile, named) != pollen:
        raise ValueError("Observed pollen is inconsistent with the fixed profile")
    return named


def two_zero_exchange(
    profile: ForwardProfile, cover: NamedComposition
) -> NamedComposition:
    """Construct a distinct cover with equal deposition when two hidden axes exist."""
    response = coefficients(profile)
    if type(cover) is not NamedComposition or cover.taxa != profile.taxa:
        raise ValueError("Cover taxon axis differs")
    _simplex(cover.values, len(response))
    zeros = [i for i, value in enumerate(response) if not value]
    if len(zeros) < 2:
        raise ValueError("Two zero-response axes are required")
    source = next((i for i in zeros if cover.values[i] > 0), None)
    if source is None:
        raise ValueError("A positive hidden mass is required for an exchange")
    destination = next(i for i in zeros if i != source)
    candidate = list(cover.values)
    shift = candidate[source] / 2
    candidate[source] -= shift
    candidate[destination] += shift
    witness = NamedComposition(profile.taxa, tuple(candidate))
    if forward(profile, witness) != forward(profile, cover):
        raise ValueError("Hidden exchange did not preserve the forward output")
    return witness


def rescale_product(
    profile: ForwardProfile, *, taxon: str, scale: Fraction
) -> ForwardProfile:
    """Keep one PPE-kernel product fixed under a declared positive rescaling."""
    _validate(profile)
    if taxon not in profile.taxa or type(scale) is not Fraction or scale <= 0:
        raise ValueError("Require a represented taxon and positive exact scale")
    index = profile.taxa.index(taxon)
    ppe = tuple(
        value * scale if i == index else value for i, value in enumerate(profile.ppe)
    )
    kernels = tuple(
        tuple(value / scale if i == index else value for i, value in enumerate(row))
        for row in profile.kernels
    )
    altered = replace(profile, ppe=ppe, kernels=kernels)
    if coefficients(altered) != coefficients(profile):
        raise ValueError("Rescaling changed the represented response")
    return altered
