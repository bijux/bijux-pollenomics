"""Check an exact two-taxon panel witness against the actual Hellinger consumer.

Integer roots describe an ideal rational fixture. Conversion to binary64 and
library evaluation are observed separately and are not covered by the theorem.
"""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import subprocess
from typing import TypedDict

from bijux_pollenomics.analysis.lra_validation.spatial.hellinger import (
    hellinger_barycentre,
)


class RootTerm(TypedDict):
    """Represent one donor's weight and scaled original/reclosed roots."""

    weight: int
    panelRoot: int
    oldA: int
    oldB: int
    newA: int
    newB: int


class PanelResult(TypedDict):
    """Separate ideal exact share from observed binary64 predictions."""

    exact_first_share: str
    post_restriction: dict[str, float]
    reweighted_restriction: dict[str, float]
    unadjusted_restriction: dict[str, float]


def checked_panel(scale: int, terms: list[RootTerm], checker: Path) -> PanelResult:
    """Check the submitted rational roots, then evaluate three actual predictions.

    Every listed donor must have strictly positive panel mass, including
    zero-weight donors. This stronger admission rule avoids reclosure of an
    undefined donor. The executable verifies the represented finite witness;
    it does not authenticate source data or prove binary64 error bounds.
    """
    fields = ("weight", "panelRoot", "oldA", "oldB", "newA", "newB")
    if type(scale) is not int or scale <= 0 or not 0 < len(terms) <= 64:
        raise ValueError("positive scale and nonempty bounded donor roster required")
    snapshot: list[RootTerm] = []
    for row in terms:
        if set(row) != set(fields) or any(
            type(value) is not int or value < 0 for value in row.values()
        ):
            raise ValueError("exact nonnegative integer root fields required")
        snapshot.append(
            RootTerm(
                weight=row["weight"],
                panelRoot=row["panelRoot"],
                oldA=row["oldA"],
                oldB=row["oldB"],
                newA=row["newA"],
                newB=row["newB"],
            )
        )
    a = sum(row["weight"] * row["oldA"] for row in snapshot)
    b = sum(row["weight"] * row["oldB"] for row in snapshot)
    request = {
        "scale": scale,
        "terms": snapshot,
        "numerator": a * a,
        "denominator": a * a + b * b,
    }
    outcome = subprocess.run(
        [str(checker)],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    if outcome.returncode != 0 or outcome.stdout.strip() != "accepted":
        raise ValueError("checker refused the represented panel witness")
    full = {}
    restricted = {}
    weights = {}
    weighted_by_mass = {}
    for i, row in enumerate(snapshot):
        key = str(i)
        old_a = Fraction(row["oldA"], scale) ** 2
        old_b = Fraction(row["oldB"], scale) ** 2
        full[key] = {
            "a": float(old_a),
            "b": float(old_b),
            "outside": float(1 - old_a - old_b),
        }
        restricted[key] = {
            "a": float(Fraction(row["newA"], scale) ** 2),
            "b": float(Fraction(row["newB"], scale) ** 2),
        }
        weights[key] = float(row["weight"])
        weighted_by_mass[key] = float(row["weight"] * row["panelRoot"])
    unconditioned = hellinger_barycentre(full, weights)
    total = unconditioned["a"] + unconditioned["b"]
    return {
        "exact_first_share": str(Fraction(a * a, a * a + b * b)),
        "post_restriction": {key: unconditioned[key] / total for key in ("a", "b")},
        "reweighted_restriction": hellinger_barycentre(restricted, weighted_by_mass),
        "unadjusted_restriction": hellinger_barycentre(restricted, weights),
    }
