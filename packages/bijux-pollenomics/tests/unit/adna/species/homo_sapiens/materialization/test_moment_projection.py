from __future__ import annotations

from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics.adna.species.homo_sapiens.materialization import (
    load_aadr_source_table,
    project_conditional_date_moments,
    reconcile_aadr_panels,
)

from .test_reconciliation import _table


def test_selected_source_rows_remain_linked_and_conflict_unresolved(
    tmp_path: Path,
) -> None:
    first = _table(
        tmp_path,
        "ho",
        [("ID", "Direct: IntCal20", "6384", "46", "3700-3632 calBCE", "59", "18")],
    )
    second = _table(
        tmp_path,
        "1240k",
        [("ID", "Direct: IntCal20", "6300", "46", "3700-3632 calBCE", "59", "18")],
    )
    reconciled = reconcile_aadr_panels((first, second))
    product = project_conditional_date_moments(reconciled, ["ID"])
    assert product["scientifically_admitted"] is False
    assert product["common_probability_law_authenticated"] is False
    assert product["interval_coverage_authenticated"] is False
    [record] = product["records"]
    assert record["status"] == "unresolved"
    assert record["reason"] == "conflicting_or_missing_panel_chronology"
    assert {row["source_sha256"] for row in record["source_rows"]} == {
        first.source.source_sha256,
        second.source.source_sha256,
    }
    # A conflicting chronology supplies no moment witness for the checker.
    assert (
        project_conditional_date_moments(
            reconciled, ["ID"], checker=Path("/usr/bin/false")
        )
        == product
    )
    assert project_conditional_date_moments(
        reconciled, [], checker=Path("/usr/bin/false")
    ) == project_conditional_date_moments(reconciled, [])
    with pytest.raises(ValueError, match="unique"):
        project_conditional_date_moments(reconciled, ["ID", "ID"])
    with pytest.raises(ValueError, match="absent"):
        project_conditional_date_moments(reconciled, ["absent"])


def test_retained_roster_through_actual_source_and_reconciliation() -> None:
    source = os.environ.get("BIJUX_AADR_MOMENT_SOURCE")
    if not source:
        pytest.skip("set BIJUX_AADR_MOMENT_SOURCE to verified retained source snapshot")
    root = Path(source)
    audit = json.loads((root / "roster.json").read_text())
    ids = audit["selected_ids"]
    assert (
        hashlib.sha256(("\n".join(ids) + "\n").encode()).hexdigest()
        == "f769218d7ad4a7a1452501b5f6bb4cda1e372f68c5e2061103e33e19b0ff0a73"
    )
    assert len(ids) == len(set(ids)) == 323
    selected = set(ids)
    tables = []
    for name, path, expected in (
        (
            "1240k",
            "data/aadr/v66/1240k/v66.1240K.aadr.PUB.anno",
            "a2b204a4d1bedb9d2e2930c1402f8414c1176afb2a1634ad3d6c7b38aaf288b3",
        ),
        (
            "ho",
            "data/aadr/v66/ho/v66.HO.aadr.PUB.anno",
            "3f571288de0578478d91126d46c30e80bd06193769ffa3e7cf50bd2885e8fdbe",
        ),
    ):
        table = load_aadr_source_table(
            root / "snapshot" / path,
            source_release="v66",
            dataset_name=name,
            expected_sha256=expected,
        )
        rows = tuple(row for row in table.rows if row.genetic_id_raw in selected)
        assert len(rows) == 323
        tables.append(replace(table, rows=rows))
    reconciliation = reconcile_aadr_panels(tables)
    product = project_conditional_date_moments(reconciliation, ids)
    checker = os.environ.get("BIJUX_LRA_AADR_FINITE_MOMENT_CHECKER")
    if checker:
        assert (
            project_conditional_date_moments(reconciliation, ids, checker=Path(checker))
            == product
        )
    records = product["records"]
    assert [row["genetic_id"] for row in records] == ids
    assert all(
        row["chronology_status"] == "exact" and len(row["source_rows"]) == 2
        for row in records
    )
    assert {
        row["genetic_id"] for row in records if row["status"] == "conditional_flag"
    } == {row["id"] for row in audit["witnesses"]}
    assert sum(row["status"] == "conditional_flag" for row in records) == 93
    flagged = sorted(
        row["genetic_id"] for row in records if row["status"] == "conditional_flag"
    )
    assert hashlib.sha256(("\n".join(flagged) + "\n").encode()).hexdigest() == (
        "2e4bb662bba44a45815c96be4b1b273520a3d2eafaac2178c961c2d0071f0a5e"
    )


def test_checked_projection_refuses_arithmetic_tampering(tmp_path: Path) -> None:
    import subprocess

    checker = os.environ.get("BIJUX_LRA_AADR_FINITE_MOMENT_CHECKER")
    if not checker:
        pytest.skip("compiled finite moment checker not selected")
    first = _table(
        tmp_path,
        "ho",
        [("ID", "Direct: IntCal20", "6384", "46", "3700-3632 calBCE", "59", "18")],
    )
    reconciliation = reconcile_aadr_panels((first,))
    plain = project_conditional_date_moments(reconciliation, ["ID"])
    checked = project_conditional_date_moments(
        reconciliation, ["ID"], checker=Path(checker)
    )
    assert checked == plain
    assert checked["common_probability_law_authenticated"] is False
    assert checked["interval_coverage_authenticated"] is False
    for raw in (b"[]", b"{", b"{}"):
        rejected = subprocess.run(
            [checker], input=raw, capture_output=True, check=False, timeout=30
        )
        assert (rejected.returncode, rejected.stdout) == (1, b"rejected\n")
    for item in (
        {
            "gap": 1,
            "stddev": 19,
            "numerator": 361,
            "denominator": 362,
            "flag": False,
        },
        {
            "gap": 1,
            "stddev": 4,
            "numerator": 16,
            "denominator": 17,
            "flag": True,
        },
        {
            "gap": 0,
            "stddev": 0,
            "numerator": 1,
            "denominator": 1,
            "flag": False,
        },
    ):
        result = subprocess.run(
            [checker],
            input=json.dumps([item]).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )
        assert (result.returncode, result.stdout) == (0, b"accepted\n")
    for item in (
        {
            "gap": 1,
            "stddev": 0,
            "numerator": 0,
            "denominator": 1,
            "flag": False,
        },
        {"gap": 1, "stddev": 0, "numerator": 1, "denominator": 1, "flag": True},
        {"gap": 0, "stddev": 0, "numerator": 0, "denominator": 1, "flag": True},
        {
            "gap": 1,
            "stddev": 1,
            "numerator": 1,
            "denominator": 0,
            "flag": False,
        },
    ):
        result = subprocess.run(
            [checker],
            input=json.dumps([item]).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )
        assert (result.returncode, result.stdout) == (1, b"rejected\n")
    with pytest.raises(ValueError, match="checker refused"):
        project_conditional_date_moments(
            reconciliation, ["ID"], checker=Path("/usr/bin/false")
        )
