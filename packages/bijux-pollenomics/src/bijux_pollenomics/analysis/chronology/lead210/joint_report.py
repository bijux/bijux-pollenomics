"""Render a finite synthetic chronology comparison with its assumption ledger."""

from __future__ import annotations

from .joint_controls import History, JointDesign, compare_controls


def _history(model: History) -> dict[str, str | None]:
    return {
        "top_age_bp": str(model.top_age_bp),
        "years_per_cm": str(model.years_per_cm),
        "hiatus_depth_cm": (
            str(model.hiatus_depth_cm) if model.hiatus_depth_cm is not None else None
        ),
        "hiatus_years": str(model.hiatus_years),
        "radiocarbon_offset_years": str(model.radiocarbon_offset_years),
    }


def build_joint_report(design: JointDesign) -> dict[str, object]:
    """Recompute a finite result and preserve the source and assumption ledger.

    Fractions are exact decimal integers or ``numerator/denominator`` strings.
    No source admission or probability is implied by this synthetic report.
    """
    result = compare_controls(design)
    witness = None
    if result.witness_history is not None and result.witness_errors is not None:
        witness = {
            "history": _history(result.witness_history),
            "controls": [
                {
                    "control_id": control.control_id,
                    "observed_age_bp": str(control.age_bp),
                    "expected_age_bp": str(result.witness_history.expected(control)),
                    "additive_error_years": str(error),
                }
                for control, error in zip(
                    design.observations, result.witness_errors, strict=True
                )
            ],
        }
    return {
        "schema_version": "synthetic-joint-age-controls.v1",
        "scope": "finite_synthetic_only",
        "age_unit": "calendar_year_bp",
        "reference_epoch": "1950_CE",
        "depth_unit": "cm",
        "numeric_encoding": "exact_rational_text",
        "assumptions": {
            "source_qualification": "not_established",
            "uncertainty": design.uncertainty_description,
            "hiatus_boundary": "older_side_at_declared_depth",
            "controls": [
                {
                    "control_id": control.control_id,
                    "source": control.source.value,
                    "depth_cm": str(control.depth_cm),
                    "observed_age_bp": str(control.age_bp),
                }
                for control in design.observations
            ],
            "histories": [_history(model) for model in design.histories],
            "joint_error_scenarios": [
                [str(error) for error in scenario]
                for scenario in design.error_scenarios
            ],
        },
        "comparison": {
            "status": result.status,
            "pairs_checked": result.pairs_checked,
            "compatible_pairs": result.compatible_pairs,
            "lead210_feasible": result.lead210_feasible,
            "radiocarbon_feasible": result.radiocarbon_feasible,
            "witness": witness,
        },
    }
