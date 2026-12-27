"""Engine-bound conversion of declared LRA taxon parameters."""

from __future__ import annotations

from typing import Any


def parameter_frame(payload: dict[str, Any]) -> Any:
    """Construct the ordered parameter frame consumed by the LRA engine.

    Pandas remains optional for generic saved-product reading. Its actual dtype
    inference is deliberately retained for the engine's versioned typed digest.
    """
    import pandas as pd

    return pd.DataFrame(
        [
            {
                "species": row["taxon"],
                "fallspeed": row["fallspeed_m_s"],
                "ppe": row["ppe"],
                "ppe.error": row["ppe_sd"],
            }
            for row in payload["parameters"]
        ]
    )
