"""Keep English score receipts tied to the requested trial and finite scores."""

from __future__ import annotations

from pathlib import Path

import pytest

from bijux_pollenomics_dev.lra_validation import retained_development as subject


@pytest.mark.parametrize("expected", ["nan", "inf", "-inf", ""])
def test_retained_score_refuses_nonfinite_or_missing_reference(expected: str) -> None:
    with pytest.raises(ValueError, match="retained_score_not_finite"):
        subject._retained_score_error(0.125, expected)


def test_retained_score_preserves_agreement_and_refuses_finite_disagreement() -> None:
    assert subject._retained_score_error(0.125, "0.125") == 0.0
    with pytest.raises(ValueError, match="retained_score_disagrees"):
        subject._retained_score_error(0.125, "0.25")


@pytest.mark.parametrize("changed", ["candidate", "fold", "result"])
def test_audit_rejects_a_swapped_trial_before_source_access(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, changed: str
) -> None:
    frozen = tmp_path / "frozen"
    attempt = "training_mean.site-fold-1"
    reservation = tmp_path / "ledger" / attempt
    reservation.mkdir(parents=True)
    (reservation / "start.json").touch()
    result = tmp_path / "results" / "training_mean.json"
    monkeypatch.setattr(
        subject,
        "read_development_attempts",
        lambda _: [
            {
                "start": {
                    "run_id": attempt,
                    "fold_id": "site-fold-1",
                    "hyperparameters": {
                        "historical_candidate_id": "training_mean",
                        "fold_id": "site-fold-1",
                    },
                    "invocation": {"result_path": str(result)},
                }
            }
        ],
    )

    with pytest.raises(ValueError, match="retained_development_trial_identity_changed"):
        subject.audit(
            frozen,
            "fitted" if changed == "candidate" else "training_mean",
            "site-fold-2" if changed == "fold" else "site-fold-1",
            result.with_name("other.json") if changed == "result" else result,
            attempt_id=attempt,
        )
    assert not result.parent.exists()
