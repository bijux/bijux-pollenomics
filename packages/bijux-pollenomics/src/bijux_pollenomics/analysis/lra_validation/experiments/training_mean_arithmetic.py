"""Exact binary64-input arithmetic for versioned training-mean products."""

from __future__ import annotations

from fractions import Fraction

from ..metrics import closed_composition


def exact_training_mean(
    compositions: dict[str, dict[str, float]], taxa: tuple[str, ...]
) -> dict[str, float]:
    """Average exact input floats and round each final fraction once to binary64."""
    return closed_composition(
        {
            taxon: float(
                sum(
                    (
                        Fraction.from_float(values[taxon])
                        for values in compositions.values()
                    ),
                    Fraction(),
                )
                / len(compositions)
            )
            for taxon in taxa
        }
    )
