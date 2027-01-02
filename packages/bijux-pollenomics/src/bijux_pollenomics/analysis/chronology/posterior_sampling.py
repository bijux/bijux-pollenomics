"""Exact controls for chronology-mixture and finite sampling interpretations."""

from fractions import Fraction


def window_count(ages: tuple[Fraction, ...], lower: Fraction, upper: Fraction) -> int:
    """Count ordered dated samples in one closed time window."""
    if (
        not isinstance(ages, tuple)
        or not ages
        or any(type(age) is not Fraction for age in ages)
        or type(lower) is not Fraction
        or type(upper) is not Fraction
        or lower > upper
        or any(a >= b for a, b in zip(ages, ages[1:], strict=False))
    ):
        raise ValueError(
            "strictly ordered exact ages and an ordered window are required"
        )
    return sum(lower <= age <= upper for age in ages)


def conditional_mark_probability(
    prevalence: Fraction, positive_selection: Fraction, negative_selection: Fraction
) -> Fraction:
    """Return the marked fraction conditional on a record being observed."""
    if any(
        type(x) is not Fraction or not 0 <= x <= 1
        for x in (prevalence, positive_selection, negative_selection)
    ):
        raise ValueError("exact probabilities in [0, 1] are required")
    positive = prevalence * positive_selection
    total = positive + (1 - prevalence) * negative_selection
    if not total:
        raise ValueError("conditional mark probability has zero observation support")
    return positive / total


def inverse_intensity_target(
    intensities: tuple[Fraction, ...], mark_probabilities: tuple[Fraction, ...]
) -> Fraction:
    """Return the expected inverse-intensity mean under independent marks."""
    if (
        not isinstance(intensities, tuple)
        or not isinstance(mark_probabilities, tuple)
        or not intensities
        or len(intensities) != len(mark_probabilities)
        or any(type(x) is not Fraction or not 0 < x <= 1 for x in intensities)
        or any(type(x) is not Fraction or not 0 <= x <= 1 for x in mark_probabilities)
    ):
        raise ValueError(
            "aligned exact mark probabilities and positive intensities required"
        )
    return sum(
        (
            intensity * probability / intensity
            for intensity, probability in zip(
                intensities, mark_probabilities, strict=True
            )
        ),
        Fraction(),
    ) / len(intensities)
