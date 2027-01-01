"""Conditional finite explanations on explicitly matched evidence support."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Evidence:
    """One named measurement or unavailable observation on declared support."""

    identity: str
    quantity: str
    unit: str
    site: str
    window: str
    ancestry: str | None
    value: Fraction | None

    def __post_init__(self) -> None:
        values = (self.identity, self.quantity, self.unit, self.site, self.window)
        if (
            any(
                not isinstance(value, str)
                or not value.strip()
                or value != value.strip()
                for value in values
            )
            or (
                self.ancestry is not None
                and (
                    not isinstance(self.ancestry, str)
                    or not self.ancestry.strip()
                    or self.ancestry != self.ancestry.strip()
                )
            )
            or (self.value is not None and type(self.value) is not Fraction)
        ):
            raise ValueError(
                "named support and an exact value or unavailable status are required"
            )


@dataclass(frozen=True, slots=True)
class Prediction:
    """An exact value on one explicitly named evidence quantity and unit."""

    evidence_id: str
    quantity: str
    unit: str
    value: Fraction

    def __post_init__(self) -> None:
        if (
            any(
                not isinstance(value, str)
                or not value.strip()
                or value != value.strip()
                for value in (self.evidence_id, self.quantity, self.unit)
            )
            or type(self.value) is not Fraction
        ):
            raise ValueError("a named prediction axis and exact value are required")


@dataclass(frozen=True, slots=True)
class Explanation:
    """One jointly specified model prediction in the ordered evidence axes."""

    identity: str
    predictions: tuple[Prediction, ...]


@dataclass(frozen=True, slots=True)
class Assessment:
    """Compatible model names and explicit unknown/dependent evidence markers."""

    compatible: tuple[str, ...]
    unavailable: tuple[str, ...]
    shared_ancestry: tuple[str, ...]
    unknown_ancestry: tuple[str, ...]


def assess(
    evidence: tuple[Evidence, ...],
    candidates: tuple[Explanation, ...],
    *,
    site: str,
    window: str,
) -> Assessment:
    """Compare exact predictions without assigning causal probabilities."""
    if (
        not evidence
        or not candidates
        or not isinstance(site, str)
        or not site.strip()
        or not isinstance(window, str)
        or not window.strip()
        or len({item.identity for item in evidence}) != len(evidence)
        or any(item.site != site or item.window != window for item in evidence)
        or any(
            not isinstance(model.identity, str)
            or not model.identity.strip()
            or model.identity != model.identity.strip()
            for model in candidates
        )
        or len({model.identity for model in candidates}) != len(candidates)
        or any(
            len(model.predictions) != len(evidence)
            or any(not isinstance(value, Prediction) for value in model.predictions)
            or any(
                (value.evidence_id, value.quantity, value.unit)
                != (item.identity, item.quantity, item.unit)
                for item, value in zip(evidence, model.predictions, strict=True)
            )
            for model in candidates
        )
    ):
        raise ValueError(
            "matched evidence and distinct complete explanations are required"
        )
    origins = tuple(
        item.ancestry
        for item in evidence
        if item.value is not None and item.ancestry is not None
    )
    return Assessment(
        tuple(
            model.identity
            for model in candidates
            if all(
                item.value is None or item.value == predicted.value
                for item, predicted in zip(evidence, model.predictions, strict=True)
            )
        ),
        tuple(item.identity for item in evidence if item.value is None),
        tuple(sorted({origin for origin in origins if origins.count(origin) > 1})),
        tuple(
            item.identity
            for item in evidence
            if item.value is not None and item.ancestry is None
        ),
    )
