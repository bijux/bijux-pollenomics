"""The active Solsø owner retains its source identities and historical report."""

import hashlib
import json
from pathlib import Path

from bijux_pollenomics_dev.ci.report_rebuild.configured_owner import (
    resolve_configured_owner,
)

ROOT = Path(__file__).resolve().parents[5]
OWNER = "countries/denmark/solsoe-source-lineage/report-products"
REPORTS = Path("docs/report/countries/denmark/solsoe-source-lineage")


def test_active_owner_and_reader_distinguish_source_epochs() -> None:
    owner = resolve_configured_owner(ROOT, OWNER)
    target = str(REPORTS / "source-correspondence.json")
    assert set(owner.expected_outputs) == {target}
    assert {
        "data/landclim/provenance/landclim-raw-predecessor.json",
        "data/landclim/raw/landclim_ii_contributors.xlsx",
        "docs/report/source-relations/neotoma/pollen-screen/report.json",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/solsoe_local_ledger.py",
    } <= set(owner.inputs)
    old = (ROOT / REPORTS / "report.json").read_bytes()
    current = (ROOT / target).read_bytes()
    assert (
        hashlib.sha256(old).hexdigest()
        == "508c3808131dddc4f4c455a42c4f16af37fe0e01793ff7e3da9562bfda9238e6"
    )
    assert (
        hashlib.sha256(current).hexdigest()
        == "658439b5e4decf4d93084b0e4f7ab070f74dfded22649027e50a0192bf80d18f"
    )
    prior, fresh = json.loads(old), json.loads(current)
    assert {key: value for key, value in prior.items() if key != "inputs"} == {
        key: value for key, value in fresh.items() if key != "inputs"
    }
    body = (ROOT / REPORTS / "README.md").read_text()
    assert "(source-correspondence.json)" in body and "(report.json)" in body


def test_portal_refuses_a_changed_current_result(tmp_path: Path) -> None:
    import shutil

    from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
        publish_scientific_routes,
    )

    relative = Path("countries/denmark/solsoe-source-lineage")
    source = ROOT / "docs/report" / relative
    destination = tmp_path / relative
    destination.mkdir(parents=True)
    (destination / "closed-central-point-selection").mkdir()
    for name in (
        "README.md",
        "report.json",
        "source-correspondence.json",
        "closed-central-point-selection/report.json",
    ):
        shutil.copyfile(source / name, destination / name)
    assert publish_scientific_routes(tmp_path) == 1
    page = (destination / "README.md").read_bytes()
    assert b"(source-correspondence.json)" in page and b"(report.json)" in page
    (destination / "source-correspondence.json").write_text("{}")
    import pytest

    with pytest.raises(ValueError, match="qualification evidence changed"):
        publish_scientific_routes(tmp_path)
    assert (destination / "README.md").read_bytes() == page
