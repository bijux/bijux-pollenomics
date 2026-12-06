"""Keep the retained lineage distinct from the current map refusal."""

from pathlib import Path
import shutil

import pytest

from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
    publish_scientific_routes,
)

ROOT = Path(__file__).resolve().parents[4]
RELATIVE = Path("source-relations/landclim/map-export-lineage")


def test_portal_preserves_current_lineage_refusal(tmp_path: Path) -> None:
    source = ROOT / "docs/report" / RELATIVE
    target = tmp_path / RELATIVE
    target.mkdir(parents=True)
    for name in ("README.md", "report.json", "rows.csv"):
        shutil.copyfile(source / name, target / name)

    assert publish_scientific_routes(tmp_path) == 1
    body = (target / "README.md").read_text()
    assert "2,510" in body
    assert "five" in body.lower()
    assert "prior" in body.lower()
    assert "refus" in body.lower()
    (target / "report.json").write_text("{}")
    with pytest.raises(ValueError, match="qualification evidence changed"):
        publish_scientific_routes(tmp_path)
    assert (target / "README.md").read_text() == body
