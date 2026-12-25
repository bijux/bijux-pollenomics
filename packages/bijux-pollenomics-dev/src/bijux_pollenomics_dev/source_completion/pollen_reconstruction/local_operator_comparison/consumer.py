"""Execute the maintained analytical and conditioning consumers on the case."""

from __future__ import annotations

from fractions import Fraction
from typing import Any

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.reconstruction.analytical import lov
from bijux_pollenomics_lra.reconstruction.composition import condition_love_cover


def execute(data: dict[str, Any], ratio: str) -> dict[str, object]:
    """Call the actual deterministic signed inverse and clipping consumers."""
    taxa = data["target"]["taxa"]
    counts = data["target"]["raw_local_panel_counts"]
    ppe = data["response"]["ppe"]
    a = data["response"]["local_response"]
    c = data["response"]["unit_background"]
    lam = float(Fraction(ratio))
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
    signed = lov(pollen, sr, parameters, counts=adjusted, stochastic=False)
    projected, status = condition_love_cover(
        signed.reshape((1, 1, 2)), np.array([True])
    )
    weights = np.asarray(a) * signed + lam * np.asarray(c)
    if not np.isfinite(weights).all() or weights.sum() <= 0:
        raise ValueError("Maintained forward response is unavailable")
    residual = weights / weights.sum() - np.asarray(counts, dtype=float) / sum(counts)
    return {
        "signed": signed.tolist(),
        "projected": projected[0, 0, :].tolist(),
        "residual": residual.tolist(),
        "feasible": bool(((signed >= 0) & (signed <= 1)).all()),
        "conditioning_status": str(status[0, 0]),
    }
