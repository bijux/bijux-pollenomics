"""An evidence transition keeps historical and candidate identities distinct."""

from hashlib import sha256
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.nordic.prediction_scope import (
    HISTORICAL_ORIGIN,
)
from bijux_pollenomics_dev.source_completion.nordic.retained_score_correspondence import (
    HISTORICAL,
    PRODUCER,
    PRODUCTS,
    RETAINED_CONTRIBUTOR_SECTION,
    qualify,
)


def test_correspondence_rejects_changed_products_and_source(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    prepared, previous, candidate = (
        tmp_path / name for name in ("prepared", "old", "new")
    )
    for path in (prepared, previous, candidate):
        path.mkdir()
    producer = repository / PRODUCER
    producer.parent.mkdir(parents=True)
    producer.write_text("candidate source")
    old_source = tmp_path / "previous.py"
    old_source.write_text("previous source")

    def digest(path: Path) -> str:
        return sha256(path.read_bytes()).hexdigest()

    for name in PRODUCTS:
        (previous / name).write_text(f"synthetic {name}")
        (candidate / name).write_bytes((previous / name).read_bytes())
    old_report = "# synthetic report\n\nSite-macro scores are synthetic.\n"
    new_report = old_report.replace(
        "Site-macro scores ",
        f"## Baseline contributors\n\n{RETAINED_CONTRIBUTOR_SECTION}\n\n"
        "Site-macro scores ",
    )
    (previous / "RESULTS.md").write_text(old_report)
    (candidate / "RESULTS.md").write_text(new_report)
    input_file = prepared / "training.json"
    input_file.write_text("selected input")
    inputs = {"runner_sha256": digest(producer)}
    (prepared / "input-manifest.json").write_text(json.dumps(inputs))
    predictions = {
        country: digest(previous / f"predictions-{country}.json")
        for country in ("DK", "FI", "NO")
    }
    common = {
        "input_identity": inputs,
        "prediction_counts": {"DK": 96, "FI": 1740, "NO": 4336},
        "prediction_sha256": predictions,
        "scored_rows": 6172,
        "cohort_sha256": digest(previous / "cohort.csv"),
        "coverage_sha256": digest(previous / "coverage.csv"),
        "prediction_table_sha256": digest(previous / "predictions.csv"),
        "scores_sha256": digest(previous / "scores.csv"),
        "site_scores_sha256": digest(previous / "site-scores.csv"),
        "training_sources_sha256": digest(previous / "training-sources.csv"),
    }
    for output in (previous, candidate):
        publication = dict(common)
        if output == candidate:
            publication["prediction_capture_origin"] = HISTORICAL_ORIGIN
        (output / "manifest.json").write_text(
            json.dumps({**publication, "results_sha256": digest(output / "RESULTS.md")})
        )
    history = {
        "qualified_current_preparation_and_scoring_producer": {
            "sha256": digest(old_source)
        },
        "preparation": {"shared_file_sha256": {"training.json": digest(input_file)}},
        "retained_publication": {
            "prediction_counts": common["prediction_counts"],
            "prediction_sha256": predictions,
            "scored_rows": common["scored_rows"],
            "matched_product_sha256": {
                **{name: digest(previous / name) for name in PRODUCTS},
                "RESULTS.md": digest(previous / "RESULTS.md"),
            },
        },
    }
    history_path = repository / HISTORICAL
    history_path.parent.mkdir(parents=True)
    history_path.write_text(json.dumps(history))
    lock = repository / "reports/source-lock.json"
    lock.parent.mkdir()
    lock.write_text(
        json.dumps({"sources": {HISTORICAL.as_posix(): digest(history_path)}})
    )

    qualified = qualify(repository, old_source, prepared, previous, candidate)
    assert qualified["candidate_producer_sha256"] == digest(producer)
    assert qualified["previous_producer_sha256"] == digest(old_source)
    (candidate / "scores.csv").write_text("altered score")
    with pytest.raises(ValueError, match="rescore product differs"):
        qualify(repository, old_source, prepared, previous, candidate)
    (candidate / "scores.csv").write_bytes((previous / "scores.csv").read_bytes())
    input_file.write_text("altered input")
    with pytest.raises(ValueError, match="training or metadata identity"):
        qualify(repository, old_source, prepared, previous, candidate)
    input_file.write_text("selected input")
    (candidate / "RESULTS.md").write_text(
        new_report.replace(
            "Historical prediction files",
            "Unverified claim. Historical prediction files",
        )
    )
    (candidate / "manifest.json").write_text(
        json.dumps(
            {
                **common,
                "prediction_capture_origin": HISTORICAL_ORIGIN,
                "results_sha256": digest(candidate / "RESULTS.md"),
            }
        )
    )
    with pytest.raises(ValueError, match="Candidate reader differs"):
        qualify(repository, old_source, prepared, previous, candidate)
