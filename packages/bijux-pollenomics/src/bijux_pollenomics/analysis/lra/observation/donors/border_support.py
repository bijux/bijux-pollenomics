"""Fixed-target comparison of domestic and cross-border donor designs."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Target:
    """One fixed target with independently qualified design outputs or missing support."""

    identity: str
    country: str
    domestic: Fraction | None
    cross_border: Fraction | None


def compare(
    targets: tuple[Target, ...],
) -> tuple[tuple[str, str, Fraction | None], ...]:
    """Classify common and design-specific support without changing the roster."""
    if not targets or any(
        not isinstance(t, Target)
        or not isinstance(t.identity, str)
        or not t.identity.strip()
        or t.identity != t.identity.strip()
        or t.country != "SE"
        or any(
            value is not None and (type(value) is not Fraction or not 0 <= value <= 1)
            for value in (t.domestic, t.cross_border)
        )
        for t in targets
    ):
        raise ValueError(
            "named Swedish targets and exact supported cover fractions required"
        )
    if len({t.identity for t in targets}) != len(targets):
        raise ValueError("target identities must be distinct")
    results: list[tuple[str, str, Fraction | None]] = []
    for target in targets:
        if target.domestic is not None and target.cross_border is not None:
            results.append(
                (target.identity, "paired", target.cross_border - target.domestic)
            )
        elif target.domestic is not None:
            results.append((target.identity, "domestic-only", None))
        elif target.cross_border is not None:
            results.append((target.identity, "cross-border-only", None))
        else:
            results.append((target.identity, "unavailable", None))
    return tuple(results)
