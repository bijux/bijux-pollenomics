"""Paired source-cover accounting on a declared weighted grid cohort."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import fsum, isfinite

from .classification import CLOSURE_TOLERANCE_PP, GROUPS


@dataclass(frozen=True)
class CellCover:
    """A single grid's older and younger modeled values on one area weight."""

    grid_id: str
    weight_km2: float
    older: Mapping[str, float]
    younger: Mapping[str, float]


_HERBS = GROUPS["non_cereal_herbs"]
_KEYS = ("OL", "AL", "Secale", "Cerealia.t", "Calluna.vulgaris", *_HERBS)


def summarize(cells: Sequence[CellCover]) -> dict[str, object]:
    """Account for paired modeled cover; empty support remains unavailable.

    Fractions retain the supplied binary64 values and weights, not the unknown
    real-valued source. Output changes are percentage points, not conversions.
    """
    if not cells:
        return {"status": "unavailable", "grid_ids": [], "weight_km2": 0.0}
    if any(not isinstance(c.grid_id, str) or not c.grid_id for c in cells):
        raise ValueError("Each cell needs a nonempty grid identity")
    if len({c.grid_id for c in cells}) != len(cells):
        raise ValueError("Repeated grid identity")

    totals = {key: [Fraction(0), Fraction(0)] for key in _KEYS}
    denominator = Fraction(0)
    for cell in cells:
        weight = cell.weight_km2
        if (
            isinstance(weight, bool)
            or not isinstance(weight, (int, float))
            or not isfinite(weight)
            or weight <= 0
        ):
            raise ValueError("Cell area must be finite and positive")
        exact_weight = Fraction(weight)
        denominator += exact_weight
        for index, values in enumerate((cell.older, cell.younger)):
            if any(key not in values for key in _KEYS):
                raise ValueError("Cell is missing a required source component")
            if any(
                isinstance(values[key], bool)
                or not isinstance(values[key], (int, float))
                or not isfinite(values[key])
                or values[key] < 0
                or values[key] > 100
                for key in _KEYS
            ):
                raise ValueError("Source percentages must be finite and within 0–100")
            if (
                values["AL"] > values["OL"] + CLOSURE_TOLERANCE_PP
                or abs(values["AL"] - values["Secale"] - values["Cerealia.t"])
                > CLOSURE_TOLERANCE_PP
                or abs(
                    values["OL"]
                    - fsum(
                        (
                            values["AL"],
                            values["Calluna.vulgaris"],
                            *(values[key] for key in _HERBS),
                        )
                    )
                )
                > CLOSURE_TOLERANCE_PP
            ):
                raise ValueError("Source components do not reconcile on open land")
            for key in _KEYS:
                totals[key][index] += exact_weight * Fraction(values[key])

    means = {
        key: tuple(value / denominator for value in pair)
        for key, pair in totals.items()
    }
    old_ol, new_ol = means["OL"]
    old_al, new_al = means["AL"]
    ol_change = new_ol - old_ol
    al_change = new_al - old_al
    heath_change = means["Calluna.vulgaris"][1] - means["Calluna.vulgaris"][0]
    rye_old, rye_new = means["Secale"]
    other_old, other_new = means["Cerealia.t"]
    herb_old = sum((means[key][0] for key in _HERBS), Fraction())
    herb_new = sum((means[key][1] for key in _HERBS), Fraction())
    cereal_closure_old = old_al - rye_old - other_old
    cereal_closure_new = new_al - rye_new - other_new
    open_closure_old = old_ol - old_al - means["Calluna.vulgaris"][0] - herb_old
    open_closure_new = new_ol - new_al - means["Calluna.vulgaris"][1] - herb_new
    result: dict[str, object] = {
        "status": "available",
        "grid_ids": sorted(c.grid_id for c in cells),
        "weight_km2": float(denominator),
        "older_ol_percent": float(old_ol),
        "younger_ol_percent": float(new_ol),
        "older_al_percent": float(old_al),
        "younger_al_percent": float(new_al),
        "ol_change_pp": float(ol_change),
        "al_change_pp": float(al_change),
        "noncereal_change_pp": float(ol_change - al_change),
        "rye_change_pp": float(means["Secale"][1] - means["Secale"][0]),
        "other_cereal_change_pp": float(
            means["Cerealia.t"][1] - means["Cerealia.t"][0]
        ),
        "heath_change_pp": float(heath_change),
        "other_open_change_pp": float(ol_change - al_change - heath_change),
        "herb_change_pp": float(herb_new - herb_old),
        "cereal_closure_older_pp": float(cereal_closure_old),
        "cereal_closure_younger_pp": float(cereal_closure_new),
        "cereal_closure_change_pp": float(cereal_closure_new - cereal_closure_old),
        "open_closure_older_pp": float(open_closure_old),
        "open_closure_younger_pp": float(open_closure_new),
        "open_closure_change_pp": float(open_closure_new - open_closure_old),
        "closure_tolerance_pp": CLOSURE_TOLERANCE_PP,
    }
    if old_ol == 0 or new_ol == 0:
        result.update(
            {
                "composition_status": "zero_open_denominator",
                "level_term_pp": None,
                "mix_term_pp": None,
            }
        )
    else:
        old_share, new_share = old_al / old_ol, new_al / new_ol
        result.update(
            {
                "composition_status": "available",
                "level_term_pp": float((old_share + new_share) * ol_change / 2),
                "mix_term_pp": float((old_ol + new_ol) * (new_share - old_share) / 2),
            }
        )
    return result
