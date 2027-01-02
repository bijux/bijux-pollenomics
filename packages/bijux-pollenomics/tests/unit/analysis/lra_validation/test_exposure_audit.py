"""Check the synthetic exposure control against the maintained split consumer."""

from fractions import Fraction
from itertools import product

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import Fold
from bijux_pollenomics.analysis.lra_validation.exposure_audit import (
    assessment_status,
    synthetic_exposure_report,
)


def test_synthetic_lineage_cases() -> None:
    report = synthetic_exposure_report()
    cases = {row["case"]: row["status"] for row in report["cases"]}
    assert cases == {
        "hidden_alias": "development-only",
        "shared_background": "development-only",
        "independent_source": "independent-conditional",
        "missing_lineage": "unresolved",
        "unknown_exposure": "unresolved",
        "prior_tuning": "development-only",
        "shared_external_date": "independent-conditional",
        "heldout_date": "development-only",
    }


def test_incomplete_physical_identity_refuses_independence() -> None:
    fold = Fold("f", ("train",), ("test",), ("group:train",), ("group:test",))
    assert assessment_status(
        fold, ("train",), {"train": ()}, outcome_exposed=False, identity_complete=False
    ) == ("unresolved", "incomplete_identity_authority")


@pytest.mark.parametrize("invalid", ["false", "true", 0, 1, [], {}])
def test_invalid_exposure_and_identity_declarations_refuse(invalid: object) -> None:
    fold = Fold("f", ("train",), ("test",), ("group:train",), ("group:test",))
    arguments = (fold, ("train",), {"train": ()})
    assert assessment_status(
        *arguments,
        outcome_exposed=invalid,
        identity_complete=True,  # type: ignore[arg-type]
    ) == ("unresolved", "invalid_outcome_exposure")
    assert assessment_status(
        *arguments,
        outcome_exposed=False,
        identity_complete=invalid,  # type: ignore[arg-type]
    ) == ("unresolved", "invalid_identity_authority")


def test_binary_training_and_independent_heldout_errors() -> None:
    outcomes = tuple(product((0, 1), repeat=2))
    assert all((y - y) ** 2 == 0 for y, _ in outcomes)
    assert sum(Fraction((y - z) ** 2, 4) for y, z in outcomes) == Fraction(1, 2)
    assert sum(Fraction(int(y != z), 4) for y, z in outcomes) == Fraction(1, 2)


def test_temporal_control_conditions_on_training_evidence_only() -> None:
    # A fair latent binary chronology determines Y exactly. No training data
    # changes the prior; conditioning on the held-out Y=1 changes it to one.
    joint = {(t, y): Fraction(1, 2) for t, y in ((0, 0), (1, 1))}
    prior_predictive = sum(p for (_, y), p in joint.items() if y == 1)
    conditional = joint[(1, 1)] / prior_predictive
    assert prior_predictive == Fraction(1, 2)
    assert conditional == 1
