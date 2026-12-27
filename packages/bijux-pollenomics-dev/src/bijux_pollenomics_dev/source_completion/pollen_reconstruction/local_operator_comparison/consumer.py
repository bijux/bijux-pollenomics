"""Execute the maintained analytical and conditioning consumers on the case."""

from __future__ import annotations

from fractions import Fraction
from typing import Any

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.reconstruction import analytical, composition

from .contract import validate_axes


def execute(data: dict[str, Any], ratio: str) -> dict[str, object]:
    """Call the actual deterministic signed inverse and clipping consumers."""
    taxa = data["target"]["taxa"]
    counts = data["target"]["raw_local_panel_counts"]
    ppe = data["response"]["ppe"]
    a = data["response"]["local_response"]
    c = data["response"]["unit_background"]
    validate_axes(taxa, counts, a, c)
    if len(ppe) != 2 or any(not np.isfinite(value) or value <= 0 for value in ppe):
        raise ValueError("Invalid productivity axis")
    lam = float(Fraction(ratio))
    if not np.isfinite(lam) or lam < 0:
        raise ValueError("Invalid background ratio")
    local_factors = np.asarray(a, dtype=float) / np.asarray(ppe, dtype=float)
    adjusted = pd.Series(np.asarray(counts, dtype=float) / local_factors, index=taxa)
    sr = pd.Series(
        lam * np.asarray(c, dtype=float) / np.asarray(a, dtype=float), index=taxa
    )
    pollen = pd.DataFrame(
        {
            "age": [0],
            **{name: [count] for name, count in zip(taxa, counts, strict=True)},
        }
    )
    parameters = {
        "ppes": pd.DataFrame(
            {
                "Taxon": taxa,
                "fallspeed": [0.024, 0.035],
                "ppe": ppe,
                "ppe.error": [0.0, 0.0],
            }
        ),
        "error": False,
    }
    signed = analytical.lov(pollen, sr, parameters, counts=adjusted, stochastic=False)
    projected, status = composition.condition_love_cover(
        signed.reshape((1, 1, 2)), np.array([True])
    )
    weights = np.asarray(a) * signed + lam * np.asarray(c)
    if not np.isfinite(weights).all() or weights.sum() <= 0:
        raise ValueError("Maintained forward response is unavailable")
    forward = weights / weights.sum()
    residual = forward - np.asarray(counts, dtype=float) / sum(counts)
    conditioned_weights = np.asarray(a) * projected[0, 0, :] + lam * np.asarray(c)
    if not np.isfinite(conditioned_weights).all() or conditioned_weights.sum() <= 0:
        raise ValueError("Conditioned forward response is unavailable")
    projected_forward = conditioned_weights / conditioned_weights.sum()
    projected_residual = projected_forward - np.asarray(counts, dtype=float) / sum(
        counts
    )
    return {
        "signed": signed.tolist(),
        "projected": projected[0, 0, :].tolist(),
        "residual": residual.tolist(),
        "forward": forward.tolist(),
        "projected_forward": projected_forward.tolist(),
        "projected_residual": projected_residual.tolist(),
        "feasible": bool(((signed >= 0) & (signed <= 1)).all()),
        "conditioning_status": str(status[0, 0]),
    }
