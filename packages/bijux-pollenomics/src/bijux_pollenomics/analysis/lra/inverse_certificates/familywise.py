"""A fixed-family Bonferroni decision with explicit missingness."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Hypothesis:
    """A named predeclared primary or exploratory hypothesis."""

    name: str
    p_value: Fraction | None
    primary: bool


@dataclass(frozen=True)
class Decision:
    """A confirmatory decision or an exploratory observation."""

    name: str
    rejected: bool | None


def bonferroni(family: tuple[Hypothesis, ...], alpha: Fraction) -> tuple[Decision, ...]:
    """Control familywise error for valid primary p-values under any dependence."""
    if not isinstance(alpha, Fraction) or not 0 < alpha < 1:
        raise ValueError(
            "alpha must be an exact fraction strictly between zero and one"
        )
    if not family or any(
        not isinstance(h, Hypothesis)
        or not isinstance(h.name, str)
        or not h.name.strip()
        or h.name != h.name.strip()
        or type(h.primary) is not bool
        or (
            h.p_value is not None
            and (not isinstance(h.p_value, Fraction) or not 0 <= h.p_value <= 1)
        )
        for h in family
    ):
        raise ValueError("hypotheses require names, roles and valid p-values")
    if len({h.name for h in family}) != len(family):
        raise ValueError("hypothesis names must be unique")
    primary = tuple(h for h in family if h.primary)
    if not primary or any(h.p_value is None for h in primary):
        raise ValueError("all predeclared primary p-values must be available")
    threshold = alpha / len(primary)
    return tuple(
        Decision(
            h.name,
            h.p_value <= threshold if h.primary and h.p_value is not None else None,
        )
        for h in family
    )
