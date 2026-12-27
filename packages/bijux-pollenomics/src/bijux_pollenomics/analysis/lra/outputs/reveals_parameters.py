"""Optional engine-bound comparison of saved REVEALS parameter identity."""

from __future__ import annotations

import re
from typing import Any


def verify_reveals_parameter_identity(
    scientific: dict[str, Any], request: dict[str, Any]
) -> None:
    """Compare the versioned typed digest without authenticating source values.

    Only standalone REVEALS with a recorded versioned digest is supported. The
    optional engine and pandas version/dtype environment must be available and
    compatible. This does not rerun the estimator or approve its parameters.
    """
    if (
        request.get("operation") != "reveals"
        or scientific.get("algorithm") != "REVEALS"
    ):
        raise ValueError("Typed parameter verification is unavailable for this profile")
    parameters = scientific.get("parameters")
    witness = (
        parameters.get("typed_input_identity") if isinstance(parameters, dict) else None
    )
    if (
        not isinstance(witness, dict)
        or witness.get("version") != "typed-scientific-input-v1"
    ):
        raise ValueError("Typed parameter identity witness is unavailable")
    digests = witness.get("digests")
    refusals = witness.get("refusals")
    recorded = digests.get("params") if isinstance(digests, dict) else None
    if (
        not isinstance(recorded, str)
        or re.fullmatch(r"[0-9a-f]{64}", recorded) is None
        or not isinstance(refusals, dict)
        or "params" in refusals
    ):
        raise ValueError("Typed parameter identity witness is unavailable")
    try:
        from bijux_pollenomics_lra.provenance.typed_identity import typed_sha256_object

        from ..execution.parameter_frames import parameter_frame

        computed = typed_sha256_object(parameter_frame(request))
    except (ImportError, TypeError, ValueError) as exc:
        raise ValueError(
            "Typed parameter comparison is unavailable in this environment"
        ) from exc
    if computed != recorded:
        raise ValueError("Typed parameter digest differs from request parameters")
