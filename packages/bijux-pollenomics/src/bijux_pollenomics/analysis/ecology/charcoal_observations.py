"""Finite conditional charcoal observations under alternative deposition histories."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class CharcoalHistory:
    """One joint emission and deposition history on named sample support."""

    identity: str
    site: str
    sample_ids: tuple[str, ...]
    emissions: tuple[Fraction, ...]
    deposition: tuple[Fraction, ...]

    def __post_init__(self) -> None:
        if (
            any(
                not isinstance(value, str) or not value.strip()
                for value in (self.identity, self.site, *self.sample_ids)
            )
            or not self.sample_ids
            or len(set(self.sample_ids)) != len(self.sample_ids)
            or len(self.emissions) != len(self.sample_ids)
            or len(self.deposition) != len(self.sample_ids)
            or any(
                type(value) is not Fraction or value < 0
                for value in (*self.emissions, *self.deposition)
            )
        ):
            raise ValueError(
                "named sample support and nonnegative exact history are required"
            )

    @property
    def fragments(self) -> tuple[Fraction, ...]:
        """Return synthetic sampled fragment counts, not fire-event counts."""
        return tuple(
            a * b for a, b in zip(self.emissions, self.deposition, strict=True)
        )


def compatible_histories(
    candidates: tuple[CharcoalHistory, ...],
    *,
    site: str,
    sample_ids: tuple[str, ...],
    observations: tuple[Fraction | None, ...],
) -> tuple[str, ...]:
    """Match exact fragment observations; None means unreported, not zero."""
    if (
        not candidates
        or not isinstance(site, str)
        or not site.strip()
        or not sample_ids
        or len(sample_ids) != len(observations)
        or any(not isinstance(value, str) or not value.strip() for value in sample_ids)
        or len(set(sample_ids)) != len(sample_ids)
        or any(
            value is not None and (type(value) is not Fraction or value < 0)
            for value in observations
        )
        or len({history.identity for history in candidates}) != len(candidates)
        or any(
            history.site != site or history.sample_ids != sample_ids
            for history in candidates
        )
    ):
        raise ValueError(
            "aligned named support, distinct histories and valid observations required"
        )
    return tuple(
        history.identity
        for history in candidates
        if all(
            observed is None or observed == predicted
            for observed, predicted in zip(observations, history.fragments, strict=True)
        )
    )
