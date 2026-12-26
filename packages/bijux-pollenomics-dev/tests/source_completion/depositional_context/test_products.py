"""Private outputs preserve cardinality, source text and qualified missing states."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.source_completion.depositional_context import products
from bijux_pollenomics_dev.source_completion.depositional_context.roles import (
    context_role,
)


def _rows() -> list[dict[str, Any]]:
    return [
        context_role(
            partition="neotoma",
            record_id=unit,
            site_id="same-site",
            locator="fixture",
            literal=literal,
            country_status="unresolved",
        ).payload()
        for unit, literal in [("u", None), ("v", "")]
    ]


@pytest.mark.parametrize("formula", ["=1+2", "+1+2", "-1+2", "@SUM(1,2)", "\t-1+2"])
def test_csv_preserves_null_and_empty_literal_without_formula_execution(
    formula: str,
) -> None:
    rows = _rows()
    decoded = list(csv.DictReader(io.StringIO(products.csv_bytes(rows).decode())))
    assert [json.loads(row["literal_context"]) for row in decoded] == [None, ""]
    assert len(products.context_matrix(rows)) == 1
    assert products.context_matrix(rows)[0]["context_claims"] == 2
    rows[0]["source_record_id"] = formula
    with pytest.raises(ValueError, match="spreadsheet"):
        products.csv_bytes(rows)


def test_renderers_escape_source_text_without_granting_receptor_admission() -> None:
    rows = _rows()
    rows[0]["source_record_id"] = "<script>alert(1)</script>"
    html = products.review_html(rows).decode()
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "No model is admitted" in html
    svg = products.matrix_svg(rows).decode()
    assert "not independent basins" in svg
    assert "not a timeless receptor" in svg


def test_private_publication_checks_peer_hashes_and_unit_not_site_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        "bijux_pollenomics_dev.source_completion.depositional_context.products.subprocess.check_output",
        lambda *args, **kwargs: "fixture-revision\n",
    )
    destination = tmp_path / "artifacts/context"
    products.publish(tmp_path, destination, {"roles": _rows()}, ["fixture"])
    manifest = json.loads((destination / "manifest.json").read_text())
    assert manifest["role_rows"] == manifest["source_records"] == 2
    assert destination.stat().st_mode & 0o077 == 0
    for name, expected in manifest["product_sha256"].items():
        assert hashlib.sha256((destination / name).read_bytes()).hexdigest() == expected
        assert (destination / name).stat().st_mode & 0o077 == 0
    before = (destination / "basin-roles.csv").read_bytes()
    with pytest.raises(ReportRebuildError, match="absent"):
        products.publish(tmp_path, destination, {"roles": _rows()}, ["fixture"])
    assert (destination / "basin-roles.csv").read_bytes() == before
