"""Replay the retained 192-grain counterfactual on its fixed response model."""

from dataclasses import asdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics_lra.reconstruction.uncertainty.cover_resolution import (
    exact_cover_resolution,
)
from bijux_pollenomics_lra.reconstruction.uncertainty.homogeneous_counting import (
    homogeneous_two_taxon_counting_set,
)

_SOURCE = "reports/science/pollen-reconstruction/nordic-coupled-workflow/love-counting-uncertainty.json"
_SHA256 = "dacbf97b1cd1753cc3e1f1ca4846a428ac9a4271ac77ea9d6f22de59953e6cee"
_SAMPLE = "neotoma-53995-39238-cal-bp-3200-3700"
_WITHHELD = "neotoma-54001-39241-cal-bp-3200-3700"


def replay(repository: Path) -> dict[str, Any]:
    """Bind the published context, then reevaluate the maintained counting consumer."""
    raw = (repository / _SOURCE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != _SHA256:
        raise ValueError("Retained Nordic counting report identity differs")
    source = json.loads(raw)
    (row,) = (
        item
        for item in source["cases"]
        if item["identity"]["local_predictor"] == _SAMPLE
        and item["identity"]["withheld"] == _WITHHELD
    )
    context = row["fixed_context"]
    counts = context["local_sample"]["counts"]
    if (
        context["local_sample"]["sample_id"] != _SAMPLE
        or [p["taxon"] for p in context["parameters"]] != ["Betula", "Ulmus"]
        or counts != [151, 41]
        or sum(counts) != row["restricted_panel_N"]
    ):
        raise ValueError("Retained sample, ordered taxon or effort identity differs")
    counting = homogeneous_two_taxon_counting_set(
        counts,
        row["local_coefficients"],
        row["regional_deposition"],
        taxon_measured=[True, True],
    )
    if json.loads(json.dumps(asdict(counting))) != row["confidence_set"]:
        raise ValueError("Maintained counting result differs from the retained context")
    result = exact_cover_resolution(counting, Fraction(1, 10), Fraction(1, 5))
    return {
        "source": _SOURCE,
        "source_sha256": _SHA256,
        "sample_id": _SAMPLE,
        "withheld": _WITHHELD,
        "taxa": ["Betula", "Ulmus"],
        "counts": counts,
        "local_coefficients": counting.local_coefficients,
        "regional_deposition": counting.regional_deposition,
        **asdict(result),
    }
