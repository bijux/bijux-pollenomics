"""The standalone metadata verdict retains its governed evidence boundary."""

from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
VERIFIER = (
    ROOT
    / "reports/science/publication-correspondence/landclim-metadata-integrity/verify.py"
)


@pytest.fixture
def verifier() -> Any:
    spec = importlib.util.spec_from_file_location(
        "landclim_metadata_verifier", VERIFIER
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_retained_verdict_matches_governed_products(verifier: Any) -> None:
    verifier.main()


@pytest.mark.parametrize(
    ("group", "field", "value"),
    [
        ("claim_boundary", "historical_chronologies_authenticated", 1128),
        ("claim_boundary", "historical_chronologies_authenticated", False),
        ("claim_boundary", "historical_current_revision_matches", 1),
        ("claim_boundary", "historical_primary_pollen_counts_authenticated", 1),
        ("claim_boundary", "per_sequence_rights_cleared", 1),
        ("claim_boundary", "scientific_approval", True),
        ("claim_boundary", "essd_full_reproduction", True),
        ("claim_boundary", "publication_specific_r_executed", True),
        ("claim_boundary", "pft_discrepancy_resolved", True),
        ("claim_boundary", "publication_metadata_rows_authenticated", 1),
        ("counts", "metadata_rows", 1),
        ("counts", "null_cells", 1),
        ("counts", "exact_zero_tokens", 1),
        ("counts", "worksheet_rows", 1),
        ("counts", "columns", 1),
    ],
)
def test_coherently_relocked_claim_or_denominator_tampering_refuses(
    verifier: Any, tmp_path: Path, group: str, field: str, value: object
) -> None:
    result = deepcopy(json.loads(verifier.REPORT.read_text()))
    result[group][field] = value
    result_path = tmp_path / "result.json"
    result_path.write_text(json.dumps(result), encoding="utf-8")
    lock = json.loads((ROOT / "reports/source-lock.json").read_text())
    lock["sources"][
        "reports/science/publication-correspondence/landclim-metadata-integrity/result.json"
    ] = hashlib.sha256(result_path.read_bytes()).hexdigest()
    lock_path = tmp_path / "source-lock.json"
    lock_path.write_text(json.dumps(lock), encoding="utf-8")
    verifier.REPORT = result_path
    verifier.LOCK = lock_path
    with pytest.raises(ValueError):
        verifier.main()


def test_result_changed_without_lock_refuses(verifier: Any, tmp_path: Path) -> None:
    result_path = tmp_path / "result.json"
    result_path.write_bytes(verifier.REPORT.read_bytes() + b" ")
    verifier.REPORT = result_path
    with pytest.raises(ValueError):
        verifier.main()


def test_relocked_result_does_not_claim_historical_check_identity(
    verifier: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = deepcopy(json.loads(verifier.REPORT.read_text()))
    for index, check in enumerate(result["checks"]):
        if check["id"] != "ESB-006-denominator-and-refusal-closure":
            check["id"] = f"unverified-{index}"
    result["mutation_results"] = {
        f"unverified-{i}": "StudyInputProductError" for i in range(9)
    }
    result_path = tmp_path / "result.json"
    result_path.write_text(json.dumps(result), encoding="utf-8")
    lock = json.loads((ROOT / "reports/source-lock.json").read_text())
    lock["sources"][
        "reports/science/publication-correspondence/landclim-metadata-integrity/result.json"
    ] = hashlib.sha256(result_path.read_bytes()).hexdigest()
    lock_path = tmp_path / "source-lock.json"
    lock_path.write_text(json.dumps(lock), encoding="utf-8")
    verifier.REPORT = result_path
    verifier.LOCK = lock_path
    verifier.main()
    output = capsys.readouterr().out
    assert "not rerun" in output
    assert "eight" not in output and "nine" not in output
