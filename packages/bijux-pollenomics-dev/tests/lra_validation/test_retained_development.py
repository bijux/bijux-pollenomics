"""Keep English score receipts tied to the requested trial and finite scores."""

from __future__ import annotations

import csv
import gzip
import json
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


@pytest.mark.parametrize(
    ("control", "error"),
    [
        ("permuted", None),
        ("missing_refusal", "retained_attempted_site_bin_roster_changed"),
        ("substituted_bin", "retained_attempted_site_bin_roster_changed"),
        ("single_count_swap", "retained_observed_taxon_disagrees_across_candidates"),
        ("joint_count_swap", "retained_observed_taxon_panel_changed"),
    ],
)
def test_retained_panel_reconciles_source_bins_and_taxa(
    tmp_path: Path, control: str, error: str | None
) -> None:
    assets = Path(__file__).resolve().parents[4] / "docs/report/pollen-reconstruction"
    design = json.loads((assets / "author-development-design.json").read_text())
    with (assets / "scores.csv").open(newline="") as stream:
        scores = list(csv.DictReader(stream))
    with gzip.open(
        assets / "author-development-predictions.csv.gz", "rt", newline=""
    ) as stream:
        predictions = list(csv.DictReader(stream))
    taxon_names = sorted({row["taxon"] for row in predictions})
    target = ("site-fold-1", "BECKHAM", "50")
    if control == "permuted":
        scores.reverse()
        predictions.reverse()
    if control == "missing_refusal":
        refused = next(
            row
            for row in scores
            if subject._key(row) == ("site-fold-2", "COMERSLA", "8500")
            and row["status"] == "refused"
        )
        scores.remove(refused)
    if control == "substituted_bin":
        for row in (*scores, *predictions):
            if subject._key(row) == target:
                row["bin_id_bp"] = "51"
    if control in {"single_count_swap", "joint_count_swap"}:
        for row in predictions:
            if subject._key(row) != target:
                continue
            if (
                control == "single_count_swap"
                and row["candidate_id"] != "training_mean"
            ):
                continue
            if row["taxon"] in {"Abies alba", "Poaceae"}:
                row["observed_count"] = {"Abies alba": "603", "Poaceae": "0"}[
                    row["taxon"]
                ]
    path = tmp_path / "predictions.csv.gz"
    with gzip.open(path, "wt", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(predictions[0]))
        writer.writeheader()
        writer.writerows(predictions)

    if error:
        with pytest.raises(ValueError, match=error):
            subject._audited_panel(
                design, scores, path, taxon_names, "training_mean", "site-fold-1"
            )
    else:
        attempts, fitted, common = subject._audited_panel(
            design, scores, path, taxon_names, "clr_rbf_q25_ridge_0.001", "site-fold-2"
        )
        assert len(common) == 174
        assert len(attempts) == 62
        assert len(fitted) == 61
        assert ("site-fold-2", "COMERSLA", "8500") not in fitted
