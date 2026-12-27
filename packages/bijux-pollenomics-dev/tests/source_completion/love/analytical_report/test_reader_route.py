"""Keep current execution instructions separate from the issued numerical account."""

import hashlib
from pathlib import Path
import shutil

from bijux_pollenomics.reporting.presentation.report_portal import publish_report_portal
from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
    load_routes,
    render_route,
)

ROOT = Path(__file__).absolute().parents[6]


def test_actual_portal_preserves_issued_evidence_and_current_reader(
    tmp_path: Path,
) -> None:
    report = ROOT / "reports/science/analytical-love-ring-sensitivity/report.json"
    old = report.read_bytes()
    assert (
        hashlib.sha256(old).hexdigest()
        == "bd43a66757c4124a4df714a480675368de62d16505c9d43982a609039aba5848"
    )
    portal = tmp_path / "report"
    shutil.copytree(ROOT / "docs/report", portal)
    publish_report_portal(portal)
    reader = portal / "method-certification/analytical-love-ring-sensitivity/README.md"
    account = ROOT / "reports/science/analytical-love-ring-sensitivity/README.md"
    route = load_routes()[
        "docs/report/method-certification/analytical-love-ring-sensitivity/README.md"
    ]
    assert reader.read_bytes() == render_route(reader.read_bytes(), route)
    assert (
        route.accounts[0].report_path
        == "reports/science/analytical-love-ring-sensitivity/README.md"
    )
    assert "zero new observations" in reader.read_text().lower()
    assert "Current executed-source report" in account.read_text()
    assert "does not replace or recertify" in account.read_text()
    assert report.read_bytes() == old
