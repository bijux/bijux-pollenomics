"""Compare declared source-panel proportions within whole-model alternatives."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Endpoint:
    """Literal numerator and its explicitly declared source-panel denominator.

    The source reader must independently reconcile the sample and observation
    owners. Missing values are unknown, not zero or a terrestrial pollen sum.
    """

    sample_ids: tuple[str, ...]
    numerator: int | None
    denominator: int | None

    def proportion(self) -> Fraction | None:
        """Calculate the source-panel fraction when its denominator is usable."""
        if len(self.sample_ids) != len(set(self.sample_ids)) or any(
            not isinstance(value, str) or not value or value.strip() != value
            for value in self.sample_ids
        ):
            raise ValueError("Endpoint sample identities must be distinct")
        for value in (self.numerator, self.denominator):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError("Source-panel counts must be nonnegative integers")
        if not self.sample_ids:
            if self.numerator is not None or self.denominator is not None:
                raise ValueError("An empty endpoint cannot own observed counts")
            return None
        if self.numerator is None or self.denominator is None:
            return None
        if self.numerator > self.denominator:
            raise ValueError("Indicator exceeds its declared panel denominator")
        if self.denominator == 0:
            return None
        return Fraction(self.numerator, self.denominator)


@dataclass(frozen=True)
class IndicatorProfile:
    """A single literal indicator and two windows under one source model."""

    dataset_id: str
    site_id: str
    chronology_id: str
    indicator: str
    denominator_definition: str
    older: Endpoint
    younger: Endpoint


def profile_direction(profile: IndicatorProfile) -> dict[str, object]:
    """Return an exact conditional proportion change or an explicit refusal."""
    if any(
        not isinstance(value, str) or not value or value.strip() != value
        for value in (
            profile.dataset_id,
            profile.site_id,
            profile.chronology_id,
            profile.indicator,
            profile.denominator_definition,
        )
    ):
        raise ValueError("Source profile and denominator identities are required")
    older, younger = profile.older.proportion(), profile.younger.proportion()
    if set(profile.older.sample_ids) & set(profile.younger.sample_ids):
        raise ValueError("A sample cannot occupy both disjoint endpoint windows")
    common = {
        "dataset_id": profile.dataset_id,
        "site_id": profile.site_id,
        "chronology_id": profile.chronology_id,
        "indicator": profile.indicator,
        "denominator_definition": profile.denominator_definition,
        "older_sample_ids": sorted(profile.older.sample_ids),
        "younger_sample_ids": sorted(profile.younger.sample_ids),
        "older_numerator": profile.older.numerator,
        "older_denominator": profile.older.denominator,
        "younger_numerator": profile.younger.numerator,
        "younger_denominator": profile.younger.denominator,
        "scope": "conditional_source_panel_not_vegetation_cover_or_selected_chronology",
    }
    if older is None or younger is None:
        return {
            **common,
            "status": "comparison_unavailable",
            "difference": None,
            "direction": None,
        }
    change = younger - older
    return {
        **common,
        "status": "conditional_source_panel_comparison",
        "difference": str(change),
        "direction": "increase"
        if change > 0
        else "decrease"
        if change < 0
        else "unchanged",
    }


def compare_alternatives(
    first: IndicatorProfile, second: IndicatorProfile
) -> dict[str, object]:
    """Report model-conditional sign changes without selecting a preferred model."""
    if (
        first.dataset_id != second.dataset_id
        or first.site_id != second.site_id
        or first.indicator != second.indicator
        or first.denominator_definition != second.denominator_definition
        or first.chronology_id == second.chronology_id
    ):
        raise ValueError(
            "Alternative profiles must share their source panel and have different models"
        )
    first_row, second_row = profile_direction(first), profile_direction(second)
    rows = sorted((first_row, second_row), key=lambda row: str(row["chronology_id"]))
    directions = [row["direction"] for row in rows]
    status = (
        "comparison_unavailable_under_both"
        if directions == [None, None]
        else "comparison_lost_under_alternative"
        if None in directions
        else "stable_direction"
        if directions[0] == directions[1]
        else "sign_reversal"
        if set(directions) == {"increase", "decrease"}
        else "direction_changes_to_or_from_zero"
    )
    return {
        "dataset_id": first.dataset_id,
        "site_id": first.site_id,
        "indicator": first.indicator,
        "status": status,
        "profiles": rows,
        "probabilities": None,
    }
