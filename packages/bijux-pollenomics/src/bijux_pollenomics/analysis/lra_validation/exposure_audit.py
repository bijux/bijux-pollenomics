"""Illustrate held-out source ancestry with the maintained split consumer.

This finite control is synthetic. It does not establish source identity or
the exposure history of any historical Pollenomics experiment.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import json

from .contracts import Fold, SiteRecord, ValidationRefusal
from .splits import assert_allowed_inputs, grouped_leave_one_out


def assessment_status(
    fold: Fold,
    inputs: Iterable[str],
    lineage: Mapping[str, Iterable[str]],
    *,
    external: Iterable[str] = (),
    outcome_exposed: bool | None,
    identity_complete: bool,
) -> tuple[str, str]:
    """Classify a declared fold, retaining unknown identity or exposure as unresolved.

    ``independent`` is conditional on the caller's complete, qualified identity
    crosswalk, lineage graph and outcome-exposure assessment. It is not a test
    of statistical independence or proof that any source history is complete.
    """
    if outcome_exposed is not None and type(outcome_exposed) is not bool:
        return "unresolved", "invalid_outcome_exposure"
    if type(identity_complete) is not bool:
        return "unresolved", "invalid_identity_authority"
    if outcome_exposed is True:
        return "development-only", "prior_outcome_exposure"
    try:
        assert_allowed_inputs(fold, inputs, lineage, admitted_external_ids=external)
    except ValidationRefusal as exc:
        if exc.reason_code == "withheld_input_leakage":
            return "development-only", exc.reason_code
        return "unresolved", exc.reason_code
    if outcome_exposed is None:
        return "unresolved", "unknown_outcome_exposure"
    if not identity_complete:
        return "unresolved", "incomplete_identity_authority"
    return "independent-conditional", "declared_lineage_and_exposure_clear"


def synthetic_exposure_report() -> dict[str, object]:
    """Check explicit synthetic cases and report the held-out chronology boundary."""
    records = (
        SiteRecord("train", "site:train"),
        SiteRecord("test", "site:test", ("core:test",)),
        SiteRecord("alias", "site:alias", ("core:test",)),
    )
    fold = next(
        f for f in grouped_leave_one_out(records) if "test" in f.test_record_ids
    )
    cases: tuple[
        tuple[
            str,
            tuple[str, ...],
            dict[str, tuple[str, ...]],
            tuple[str, ...],
            bool | None,
            bool,
            tuple[str, str],
        ],
        ...,
    ] = (
        (
            "hidden_alias",
            ("alias",),
            {"alias": ()},
            (),
            False,
            True,
            ("development-only", "withheld_input_leakage"),
        ),
        (
            "shared_background",
            ("background",),
            {"background": ("test",), "test": ()},
            ("background",),
            False,
            True,
            ("development-only", "withheld_input_leakage"),
        ),
        (
            "independent_source",
            ("train",),
            {"train": ()},
            (),
            False,
            True,
            ("independent-conditional", "declared_lineage_and_exposure_clear"),
        ),
        (
            "missing_lineage",
            ("external",),
            {},
            ("external",),
            False,
            True,
            ("unresolved", "unknown_input_lineage"),
        ),
        (
            "unknown_exposure",
            ("train",),
            {"train": ()},
            (),
            None,
            True,
            ("unresolved", "unknown_outcome_exposure"),
        ),
        (
            "prior_tuning",
            ("train",),
            {"train": ()},
            (),
            True,
            True,
            ("development-only", "prior_outcome_exposure"),
        ),
        (
            "shared_external_date",
            ("date",),
            {"date": ()},
            ("date",),
            False,
            True,
            ("independent-conditional", "declared_lineage_and_exposure_clear"),
        ),
        (
            "heldout_date",
            ("date",),
            {"date": ("test",), "test": ()},
            ("date",),
            False,
            True,
            ("development-only", "withheld_input_leakage"),
        ),
    )
    outcomes = []
    for name, inputs, graph, external, exposed, complete, expected in cases:
        actual = assessment_status(
            fold,
            inputs,
            graph,
            external=external,
            outcome_exposed=exposed,
            identity_complete=complete,
        )
        if actual != expected:
            raise AssertionError(f"{name}: expected {expected}, got {actual}")
        outcomes.append(
            {
                "case": name,
                "inputs": inputs,
                "lineage": graph,
                "admitted_external": external,
                "outcome_exposed": exposed,
                "identity_complete": complete,
                "status": actual[0],
                "reason": actual[1],
            }
        )
    return {
        "scope": "synthetic finite control; no historical exposure evidence supplied",
        "source_permission": "synthetic identities and values; no external source data",
        "assessment_stage": "before held-out outcome inspection",
        "fold": fold.as_dict(),
        "support": "two independent fair binary outcomes; complete declared synthetic ancestry",
        "chronology": {
            "model": "latent binary age state T is fair; held-out observation Y equals T",
            "training_only_predictive_probability_y1": "1/2",
            "after_heldout_y1_exposure_probability_y1": "1",
            "external_dates": "allowed only with declared ancestry and prior independent admission",
        },
        "cases": outcomes,
    }


if __name__ == "__main__":
    print(json.dumps(synthetic_exposure_report(), indent=2, sort_keys=True))
