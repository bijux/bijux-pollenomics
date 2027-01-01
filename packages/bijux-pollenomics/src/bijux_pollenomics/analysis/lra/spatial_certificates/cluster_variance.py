"""Exact finite-design and model-based variance for clustered samples."""

from __future__ import annotations

from fractions import Fraction


def design_total_variance(
    values: tuple[Fraction, ...],
    samples: tuple[frozenset[int], ...],
    probabilities: tuple[Fraction, ...],
) -> Fraction:
    """Enumerate Horvitz–Thompson total variance under a finite design."""
    n = len(values)
    if (
        not n
        or any(not isinstance(v, Fraction) for v in values)
        or not samples
        or len(samples) != len(probabilities)
    ):
        raise ValueError(
            "Finite values, sample outcomes and probabilities are required"
        )
    if (
        any(not isinstance(p, Fraction) or p < 0 for p in probabilities)
        or sum(probabilities) != 1
    ):
        raise ValueError("Design probabilities must be exact and sum to one")
    if any(
        any(
            isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < n
            for i in sample
        )
        for sample in samples
    ):
        raise ValueError("Sample indices must belong to the population")
    inclusion = tuple(
        sum(
            (
                p
                for sample, p in zip(samples, probabilities, strict=True)
                if i in sample
            ),
            Fraction(),
        )
        for i in range(n)
    )
    if any(p <= 0 for p in inclusion):
        raise ValueError("Every population unit needs positive inclusion probability")
    population_total = sum(values, Fraction())
    return sum(
        (
            p
            * (
                sum((values[i] / inclusion[i] for i in sample), Fraction())
                - population_total
            )
            ** 2
            for sample, p in zip(samples, probabilities, strict=True)
        ),
        Fraction(),
    )


def cluster_model_variance(
    weights: tuple[Fraction, ...],
    clusters: tuple[str, ...],
    variance: Fraction,
    within: Fraction,
    between: Fraction,
) -> tuple[Fraction, Fraction, Fraction]:
    """Decompose an exchangeable nested random-error covariance model."""
    if (
        not weights
        or len(weights) != len(clusters)
        or any(not isinstance(w, Fraction) for w in weights)
        or any(not isinstance(x, str) or not x for x in clusters)
    ):
        raise ValueError("Each exact weight needs a declared physical cluster")
    if (
        any(not isinstance(x, Fraction) for x in (variance, within, between))
        or not 0 <= between <= within <= variance
    ):
        raise ValueError(
            "Variance components require 0 <= between <= within <= variance"
        )
    independent = (variance - within) * sum((w * w for w in weights), Fraction())
    cluster_weights = tuple(
        sum(
            (w for w, c in zip(weights, clusters, strict=True) if c == group),
            Fraction(),
        )
        for group in sorted(set(clusters))
    )
    cluster = (within - between) * sum((w * w for w in cluster_weights), Fraction())
    regional = between * sum(weights, Fraction()) ** 2
    return independent, cluster, regional


def two_lake_model_variance(
    weights: tuple[Fraction, Fraction],
    variances: tuple[Fraction, Fraction],
    covariance: Fraction,
) -> Fraction:
    """Evaluate a positive-semidefinite two-lake model, allowing negative covariance."""
    if (
        any(not isinstance(x, Fraction) for x in (*weights, *variances, covariance))
        or any(v < 0 for v in variances)
        or covariance * covariance > variances[0] * variances[1]
    ):
        raise ValueError(
            "The two-lake covariance must be exact and positive semidefinite"
        )
    return (
        weights[0] ** 2 * variances[0]
        + weights[1] ** 2 * variances[1]
        + 2 * weights[0] * weights[1] * covariance
    )
