"""Exact conditional REVEALS direction over an ordered finite taxon panel.

The input values are rational counts and fixed deposition factors. This
research witness is not a numerical-error bound or a scientific PPE prior.
"""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class DirectionWitness:
    """Cross-products and positive PPE vectors for an unrestricted domain."""

    cross_products: tuple[Fraction, ...]
    classification: str
    increasing_ppe: tuple[Fraction, ...] | None
    decreasing_ppe: tuple[Fraction, ...] | None


def _positive_weights_for(
    terms: tuple[Fraction, ...], *, positive: bool
) -> tuple[Fraction, ...] | None:
    selected = next(
        (i for i, value in enumerate(terms) if (value > 0 if positive else value < 0)),
        None,
    )
    if selected is None:
        return None
    # Other terms retain unit weights; the chosen term dominates their
    # absolute sum even when both signs occur. All weights stay positive.
    multiplier = 1 + sum(map(abs, terms), Fraction()) / abs(terms[selected])
    return tuple(
        Fraction(1, 1) / (multiplier if i == selected else 1) for i in range(len(terms))
    )


def classify_shared_ppe_direction(
    taxa: tuple[str, ...],
    first: tuple[Fraction, ...],
    second: tuple[Fraction, ...],
    deposition: tuple[Fraction, ...],
    *,
    focal: str,
    second_taxa: tuple[str, ...],
) -> DirectionWitness:
    """Classify focal share direction across all positive shared PPE vectors.

    Counts, deposition and returned PPE use the caller-declared positional
    order; both windows must declare the same axis and deposition values. Values are
    exact Fractions, so callers must explicitly select any float representation.
    Both count totals must be positive. Classification applies to unrestricted
    positive PPE, not to a bounded or empirically qualified parameter region.
    """
    if (
        not taxa
        or any(
            type(taxon) is not str or not taxon or taxon != taxon.strip()
            for taxon in taxa
        )
        or len(set(taxa)) != len(taxa)
        or second_taxa != taxa
        or focal not in taxa
        or not (len(taxa) == len(first) == len(second) == len(deposition))
    ):
        raise ValueError(
            "A unique, shared ordered taxon axis and focal taxon are required"
        )
    if any(
        type(value) is not Fraction
        for row in (first, second, deposition)
        for value in row
    ):
        raise ValueError("Counts and deposition factors must be exact Fractions")
    if any(value < 0 for row in (first, second) for value in row):
        raise ValueError("Counts must be nonnegative")
    if sum(first) <= 0 or sum(second) <= 0 or any(value <= 0 for value in deposition):
        raise ValueError("Both totals and all deposition factors must be positive")
    a = tuple(n / k for n, k in zip(first, deposition, strict=True))
    b = tuple(n / k for n, k in zip(second, deposition, strict=True))
    index = taxa.index(focal)
    terms = tuple(b[index] * x - a[index] * y for x, y in zip(a, b, strict=True))
    increase = _positive_weights_for(terms, positive=True)
    decrease = _positive_weights_for(terms, positive=False)
    if increase and decrease:
        category = "parameter-dependent"
    elif increase:
        category = "strictly-increasing"
    elif decrease:
        category = "strictly-decreasing"
    else:
        category = "equal"
    return DirectionWitness(terms, category, increase, decrease)
