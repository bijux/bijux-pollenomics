"""Check retained dispositions without redistributing source workbooks."""

from copy import deepcopy
import json
import os
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.rootsi.cells import decoding
from bijux_pollenomics_dev.essd_reproduction import rootsi_feature_census as census
from bijux_pollenomics_dev.essd_reproduction.rootsi_census_correspondence import compare

ROOT = Path(__file__).resolve().parents[4]
REPORT = (
    ROOT
    / "reports/science/publication-correspondence/rootsi-feature-census/report.json"
)


def _report() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(REPORT.read_text()))


def test_retained_account_and_row_level_mutation_controls() -> None:
    report = _report()
    rows = report["workbooks"]
    compare(rows, report)
    eke = next(row for row in rows if row["archive_member"] == "rootsi/EKE.xls")
    assert eke["mechanical_row_count"] == 42
    assert eke["row_partition"]["complete_finite_nonnegative_positive"] == 25
    changed = deepcopy(rows)
    target = next(row for row in changed if row["archive_member"] == "rootsi/EKE.xls")
    target["anomaly_row_numbers"]["noninteger"][0] += 1
    with pytest.raises(ValueError, match="row dispositions"):
        compare(changed, report)
    for replacement in (False, 0.0):
        changed = deepcopy(rows)
        changed[0]["excel_date_mode_raw"] = replacement
        with pytest.raises(ValueError, match="row dispositions"):
            compare(changed, report)
    corrupted = deepcopy(report)
    corrupted["exclusive_row_partition"]["numeric_with_negative"] = False
    with pytest.raises(ValueError, match="partition or flag totals"):
        compare(rows, corrupted)
    for key in ("retained_workbook_count", "retained_workbook_bytes"):
        corrupted = deepcopy(report)
        corrupted[key] += 1
        with pytest.raises(ValueError, match="count or byte totals"):
            compare(rows, corrupted)
    changed = deepcopy(rows)
    changed[-1] = changed[0]
    with pytest.raises(ValueError, match="Duplicate"):
        compare(changed, report)


@pytest.mark.skipif(
    not os.environ.get("BIJUX_ROOTSI_WORKBOOK_STORE"),
    reason="private retained workbook store not selected",
)
def test_private_workbooks_match_each_retained_census_record() -> None:
    source = Path(os.environ["BIJUX_ROOTSI_WORKBOOK_STORE"])
    actual = census.census(source, census.roster(ROOT, source), decoding.parser())
    compare(actual, _report())
