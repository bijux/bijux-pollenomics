"""Reproduce synthetic finite aggregate and hybrid rotation controls."""

from fractions import Fraction as F
import json

from .certificate import encode, verify
from .checker import check
from .hidden import HiddenModel, identify, summarize
from .hybrid import RotationFrame, outer_count_status, reachable


def report() -> dict[str, object]:
    """Return checked examples; no result is a Swedish source observation."""
    zero, one, half = F(0), F(1), F(1, 2)
    permanent = HiddenModel(
        ("C", "F"), (one, zero), ((one, zero), (zero, one)), (half, half)
    )
    alternating = HiddenModel(
        ("C", "F"), (one, zero), ((zero, one), (one, zero)), (half, half)
    )
    classes = identify((permanent, alternating), 2)
    if (
        len(classes) != 1
        or classes[0].occupancy_identified
        or classes[0].transition_counts_identified
        or classes[0].transition_matrix_identified
    ):
        raise AssertionError("Expected hidden-state ambiguity was not reproduced")
    frame = RotationFrame((1, 2, 3, 4), (("C", "F", "A"),) * 4, 2, 2)
    histories = reachable(frame)
    check(frame, histories)
    examples = (("C", "C", "A", "A"), ("C", "F", "C", "F"))
    if any(not any(h.modes == m for h in histories) for m in examples):
        raise AssertionError(
            "Required permanent and recurring-fallow witnesses are missing"
        )
    impossible = RotationFrame((1, 2, 3, 4), (("C",),) * 4, 4, 4)
    excluded = reachable(impossible)
    check(impossible, excluded)
    if excluded or outer_count_status(impossible) != "unresolved":
        raise AssertionError(
            "Expected exact exclusion and unresolved outer bound differ"
        )
    certificate = encode(impossible, excluded)
    verify(certificate)
    return {
        "scope": "synthetic finite model; no historical annual states inferred",
        "missing_evidence": [
            "annual crop emissions",
            "annual chronology",
            "qualified Swedish soil and climate dynamics",
        ],
        "hidden": {
            "aggregate_detection_count_law": [
                str(p) for p in summarize(permanent, 2).aggregate_law
            ],
            "candidate_occupancies": [
                [str(x) for x in summarize(m, 2).occupancy]
                for m in (permanent, alternating)
            ],
            "candidate_transition_counts": [
                [[str(x) for x in row] for row in summarize(m, 2).transitions]
                for m in (permanent, alternating)
            ],
        },
        "hybrid": {
            "years": frame.years,
            "integrated_cultivated_units": [frame.minimum, frame.maximum],
            "admissible_histories": len(histories),
            "witness_modes": examples,
            "minimum_distinguishing_annual_observations_for_witness_pair": 1,
            "exact_four_consecutive_cultivation": "infeasible",
            "outer_four_consecutive_cultivation": "unresolved",
            "infeasibility_certificate": certificate,
        },
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
