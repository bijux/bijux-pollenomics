"""Sharp scalar moment bounds under an explicit hypothetical draw completion."""

import csv
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import io
from math import ceil, floor
from pathlib import Path
from typing import Any

from bijux_pollenomics_dev.essd_reproduction.pft_covariance.simplex_moments import (
    bounded_variance,
)

REPORT = "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe"
_SOURCE = {
    "components.csv": "f76206909c1e3dbe52b85356c070e1c7be96056c0e43fc317b9887900268b4b3",
    "contrasts.csv": "b3cd4a9220a81c15799a0b206bf07ddcd22d88e49b2e54bc00429af43e9568b3",
}
_CONDITION = "all_four_windows_defined_with_complete_five_taxon_members"


@dataclass(frozen=True, slots=True)
class CompletionVariance:
    """Sharp population variance bounds with finite equal-weight missing atoms."""

    lower: Fraction
    upper: Fraction
    minimizing_missing_value: Fraction
    maximizing_ones: int


def complete_variance(
    mean: Fraction, variance: Fraction, retained: int, attempted: int
) -> CompletionVariance:
    """Condition on the supplied retained moments and fill missing values in [0, 1].

    The retained weight times its variance is a lower bound by variance
    decomposition. Setting every missing value to the retained mean attains
    it. The objective is convex in each missing atom, so a maximum is
    attained at vertices of the completion cube. With k added ones, the
    variance is a concave quadratic in k. Check the two nearest feasible
    integers to its vertex, thereby preserving the finite support count.
    """
    if (
        type(retained) is not int
        or type(attempted) is not int
        or not 0 < retained <= attempted
        or type(mean) is not Fraction
        or type(variance) is not Fraction
        or not 0 <= variance <= bounded_variance(mean)
    ):
        raise ValueError(
            "Expected positive retained effort and feasible exact retained moments"
        )
    missing = attempted - retained
    subtotal = retained * mean
    square_total = retained * (variance + mean**2)
    vertex = min(Fraction(missing), max(Fraction(0), Fraction(attempted, 2) - subtotal))

    def objective(ones: int) -> Fraction:
        return (square_total + ones) / attempted - ((subtotal + ones) / attempted) ** 2

    ones = max((floor(vertex), ceil(vertex)), key=objective)
    return CompletionVariance(
        Fraction(retained, attempted) * variance,
        objective(ones),
        mean,
        ones,
    )


def _table(repository: Path, member: str) -> list[dict[str, str]]:
    raw = (repository / REPORT / member).read_bytes()
    if hashlib.sha256(raw).hexdigest() != _SOURCE[member]:
        raise ValueError("Retained Abborrtjärnen summary identity differs")
    rows = list(csv.DictReader(io.StringIO(raw.decode())))
    if any(
        row["conditioning_event"] != _CONDITION
        or row["requested_draws"] != "32000"
        or row["complete_draws"] != "29332"
        for row in rows
    ):
        raise ValueError("Retained Abborrtjärnen population differs")
    return rows


def replay(repository: Path) -> dict[str, Any]:
    """Check published aggregates without fabricating the missing realizations."""
    components, contrasts = (_table(repository, name) for name in _SOURCE)
    if len(components) != 20 or len(contrasts) != 30:
        raise ValueError("Retained Abborrtjärnen summary roster differs")
    (betula,) = (
        row
        for row in components
        if row["window_id"] == "3"
        and row["taxon"] == "Betula"
        and row["native_taxon_id"] == "29"
    )
    retained, attempted = int(betula["complete_draws"]), int(betula["requested_draws"])
    coverage = Fraction(retained, attempted)
    directions = {}
    for row in contrasts:
        key = (row["younger_window_id"], row["older_window_id"], row["taxon"])
        if key in directions:
            raise ValueError("Duplicate conditional contrast")
        mean = Fraction(row["mean_difference_older_minus_younger"])
        if not -1 <= mean <= 1:
            raise ValueError("Conditional contrast mean is outside its scalar support")
        directions[key] = (
            coverage * mean - (1 - coverage),
            coverage * mean + (1 - coverage),
        )
    return {
        "source_sha256": dict(_SOURCE),
        "requested": attempted,
        "retained": retained,
        "retained_variance": Fraction(betula["variance_total"]),
        "betula_window_3_variance": complete_variance(
            Fraction(betula["conditional_mean"]),
            Fraction(betula["variance_total"]),
            retained,
            attempted,
        ),
        "contrast_bounds": directions,
    }
