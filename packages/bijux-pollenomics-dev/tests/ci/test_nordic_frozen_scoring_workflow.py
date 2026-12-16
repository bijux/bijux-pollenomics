"""Keep frozen scoring regression tests on their owned CI route."""

from fnmatch import fnmatchcase
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ".github/workflows/nordic-frozen-scoring.yml"
TEST = "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_retained_score_clis.py"
ROUTING_TEST = (
    "packages/bijux-pollenomics-dev/tests/ci/test_nordic_frozen_scoring_workflow.py"
)


def test_frozen_scoring_workflow_routes_consumers_and_runs_regressions() -> None:
    document = yaml.load(
        (ROOT / WORKFLOW).read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    paths = document["on"]["pull_request"]["paths"]
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/score_execution.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/swedish_lake_scores.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/swedish_core_scores.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/nordic_heldout_scores.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/swedish_author_scores.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic_author_target_pollen.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic_direct_pollen.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/landclim_taxonomy_mass.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma_parameter_mass.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_author_target_pollen.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_lake_transfer.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_neotoma_holdout.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/metrics.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/__init__.py",
        "docs/report/regions/nordic/swedish-lake-transfer/input-manifest.json",
        "docs/report/regions/nordic/swedish-lake-transfer/prediction-freeze.json",
        "docs/report/regions/nordic/swedish-lake-transfer/protocol.json",
        "docs/report/regions/nordic/swedish-lake-transfer/inputs/metadata-SE.json.gz",
        "docs/report/regions/nordic/swedish-lake-transfer/inputs/new-source.json.gz",
        "docs/report/regions/nordic/swedish-lake-transfer/predictions/predictions-SE.json.gz",
        "docs/report/regions/nordic/swedish-lake-transfer/predictions/unexpected.json.gz",
        "docs/report/regions/nordic/swedish-lake-transfer/sealed-outcomes/outcomes-SE.json.gz",
        "docs/report/regions/nordic/swedish-lake-transfer/sealed-outcomes/unexpected.json.gz",
        "docs/report/regions/nordic/swedish-neotoma-holdout/input-manifest.json",
        "docs/report/regions/nordic/swedish-neotoma-holdout/prediction-freeze.json",
        "docs/report/regions/nordic/swedish-neotoma-holdout/protocol.json",
        "docs/report/regions/nordic/swedish-neotoma-holdout/inputs/metadata-SE.json.gz",
        "docs/report/regions/nordic/swedish-neotoma-holdout/inputs/new-source.json.gz",
        "docs/report/regions/nordic/swedish-neotoma-holdout/predictions/predictions-SE.json.gz",
        "docs/report/regions/nordic/swedish-neotoma-holdout/predictions/unexpected.json.gz",
        "docs/report/regions/nordic/swedish-neotoma-holdout/sealed-outcomes/outcomes-SE.json.gz",
        "docs/report/regions/nordic/swedish-neotoma-holdout/sealed-outcomes/unexpected.json.gz",
        "configs/ci/report-ownership.json",
        TEST,
        ROUTING_TEST,
        WORKFLOW,
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    steps = document["jobs"]["frozen-scoring"]["steps"]
    command = next(
        step["run"]
        for step in steps
        if step.get("name") == "Check frozen scoring and workflow routes"
    )
    assert TEST in command
    assert ROUTING_TEST in command
    assert "-m pytest" in command
    assert 'test "$(git rev-parse HEAD)" = "$GITHUB_SHA"' in command


def test_all_retained_score_products_trigger_frozen_scoring() -> None:
    document = yaml.load(
        (ROOT / WORKFLOW).read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    paths = document["on"]["pull_request"]["paths"]
    for cohort in ("swedish-lake-transfer", "swedish-neotoma-holdout"):
        for name in (
            "coverage.csv",
            "report.json",
            "scores.csv",
            "site-scores.csv",
            "taxon-diagnostics.csv",
        ):
            changed = f"docs/report/regions/nordic/{cohort}/{name}"
            assert any(fnmatchcase(changed, pattern) for pattern in paths), changed


def test_retained_arithmetic_pins_are_owned_and_identify_both_freezes() -> None:
    import hashlib
    import json

    from bijux_pollenomics_dev.source_completion.nordic_author_target_pollen import (
        RETAINED_HELLINGER_FREEZES,
    )

    cohorts = ("swedish-lake-transfer", "swedish-neotoma-holdout")
    identities = {
        hashlib.sha256(
            (
                ROOT / "docs/report/regions/nordic" / cohort / "prediction-freeze.json"
            ).read_bytes()
        ).hexdigest()
        for cohort in cohorts
    }
    assert RETAINED_HELLINGER_FREEZES == identities
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_text())

    def entries(value):
        if isinstance(value, dict):
            yield value
            for child in value.values():
                yield from entries(child)
        elif isinstance(value, list):
            for child in value:
                yield from entries(child)

    owners = {
        item["owner_id"]: item for item in entries(inventory) if "owner_id" in item
    }
    scorer = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic_author_target_pollen.py"
    for cohort in cohorts:
        assert (
            scorer
            in owners[f"regions/nordic/{cohort}/scored-products"]["producer_paths"]
        )
