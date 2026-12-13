"""Refuse unresolved two-taxon directions for represented REVEALS inputs."""

from __future__ import annotations

from fractions import Fraction
import math

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover


def _pair(
    values: tuple[int | float, int | float], name: str, *, positive: bool
) -> tuple[float, float]:
    if type(values) is not tuple or len(values) != 2:
        raise ValueError(f"{name} must be an ordered pair")
    converted = []
    for value in values:
        if type(value) not in (int, float):
            raise ValueError(f"{name} requires native numeric scalars")
        try:
            item = float(value)
        except OverflowError as error:
            raise ValueError(f"{name} is outside finite binary64") from error
        if not math.isfinite(item) or (item <= 0 if positive else item < 0):
            raise ValueError(f"{name} is outside its finite numeric domain")
        if type(value) is int and int(item) != value:
            raise ValueError(f"{name} loses integer identity in binary64")
        converted.append(item)
    return converted[0], converted[1]


def _focal_share(
    counts: tuple[float, float],
    ppe: tuple[float, float],
    deposition: tuple[float, float],
) -> Fraction:
    weights = [
        Fraction.from_float(n) / (Fraction.from_float(p) * Fraction.from_float(k))
        for n, p, k in zip(counts, ppe, deposition, strict=True)
    ]
    return weights[0] / sum(weights, Fraction())


def compare_reveals_direction(
    first_counts: tuple[int | float, int | float],
    second_counts: tuple[int | float, int | float],
    first_ppe: tuple[int | float, int | float],
    second_ppe: tuple[int | float, int | float],
    first_deposition: tuple[int | float, int | float],
    second_deposition: tuple[int | float, int | float],
    *,
    round_digits: int | None = None,
) -> int:
    """Return the first-minus-second focal direction or refuse numerical loss.

    All six pairs have the same caller-declared taxon order, with the focal
    taxon first. Inputs are exact as represented in binary64; this pointwise
    check does not bound a parameter interval, authenticate taxa or inputs,
    qualify physical kernels, or establish ecological accuracy. It calls the
    actual REVEALS consumer and refuses whenever its output direction differs
    from exact rational B1 arithmetic on those represented inputs. The existing
    REVEALS API and its rounding behaviour are unchanged.
    """
    if round_digits is not None and (
        type(round_digits) is not int or not 0 <= round_digits <= 15
    ):
        raise ValueError("round_digits must be None or an integer from 0 through 15")
    first = _pair(first_counts, "first_counts", positive=False)
    second = _pair(second_counts, "second_counts", positive=False)
    first_parameters = _pair(first_ppe, "first_ppe", positive=True)
    second_parameters = _pair(second_ppe, "second_ppe", positive=True)
    first_kernel = _pair(first_deposition, "first_deposition", positive=True)
    second_kernel = _pair(second_deposition, "second_deposition", positive=True)
    if not any(first) or not any(second):
        raise ValueError("Both count panels must have positive mass")
    ideal = _focal_share(first, first_parameters, first_kernel) - _focal_share(
        second, second_parameters, second_kernel
    )
    first_value = float(
        reveals_cover(first, first_parameters, first_kernel, round_digits=round_digits)[
            0
        ]
    )
    second_value = float(
        reveals_cover(
            second, second_parameters, second_kernel, round_digits=round_digits
        )[0]
    )
    exact_direction = (ideal > 0) - (ideal < 0)
    observed_direction = (first_value > second_value) - (first_value < second_value)
    if observed_direction != exact_direction:
        raise ValidationError(
            "REVEALS output does not retain the represented-input direction",
            reason_code="unresolved_reveals_direction",
        )
    return observed_direction
