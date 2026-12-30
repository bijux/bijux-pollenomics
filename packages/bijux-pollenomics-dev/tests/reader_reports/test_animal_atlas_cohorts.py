"""Reconcile current atlas readers with the entity producer's saved denominator."""

from __future__ import annotations

from importlib.resources import files
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
ENTITY = "reports/science/animal-entity-capability/report.json"
EXCLUSIONS = "docs/report/animal_atlas_exclusion_report.md"
READINESS = "docs/report/animal_atlas_readiness.md"
SCOPE = "docs/report/source-relations/dna-scope/README.md"
INTAKE = "docs/public/pollenomics-data/sources/animal-source-intake.md"


def _check_current_claim(text: str) -> None:
    account = json.loads((ROOT / ENTITY).read_bytes())
    expected = (
        f"The current animal atlas accounts for {account['normalized_sample_ids']:,} "
        f"normalized source IDs: {account['mapped_sample_ids']:,} mapped in "
        f"{account['map_feature_count']:,} locality features and "
        f"{account['excluded_sample_ids']:,} explicitly excluded."
    )
    assert expected in " ".join(text.split()), (
        "current atlas claim differs from entity account"
    )


@pytest.mark.parametrize("relative", (EXCLUSIONS, READINESS, SCOPE, INTAKE))
def test_current_reader_claim_agrees_with_entity_account(relative: str) -> None:
    _check_current_claim((ROOT / relative).read_text())


def test_matching_prose_and_template_can_still_use_the_wrong_epoch() -> None:
    current = " ".join((ROOT / INTAKE).read_text().split())
    for original, stale in (
        ("1,482 normalized", "1,468 normalized"),
        ("335 mapped", "322 mapped"),
        ("167 locality", "165 locality"),
        ("1,147 explicitly", "1,146 explicitly"),
    ):
        current = current.replace(original, stale)
    assert 322 + 1146 == 1468
    with pytest.raises(AssertionError, match="differs from entity account"):
        _check_current_claim(current)


def test_qualification_source_agrees_with_entity_account() -> None:
    package = "bijux_pollenomics.reporting.presentation.report_portal"
    routes = json.loads(
        files(package).joinpath("scientific_accounts.json").read_bytes()
    )
    fields = {
        route["reader_path"]: route["qualification"]["fields"]
        for route in routes["routes"]
        if route["reader_path"] in {EXCLUSIONS, READINESS, SCOPE}
    }
    _check_current_claim(fields[EXCLUSIONS]["consequence"])
    _check_current_claim(fields[READINESS]["matched_denominator"])
    _check_current_claim(fields[SCOPE]["consequence"])
    assert "historical animal scope uses 1,468" in fields[SCOPE]["matched_denominator"]
