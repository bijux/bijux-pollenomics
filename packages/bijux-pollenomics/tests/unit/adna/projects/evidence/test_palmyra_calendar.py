"""Preserve the author's calendar interval and its repository BP conversion."""

import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from bijux_pollenomics.adna.projects.evidence.article_samples import (
    resolve_article_sample_evidence,
)
from bijux_pollenomics.adna.workflow.normalization.chronology import (
    normalize_chronology_text,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "configs/pytest.ini").is_file()
)
BRIDGE = (
    ROOT
    / "data/adna/governance/source_library/projects/SRP073444/paper_table_s1_sample_bridge.csv"
)


def test_palmyra_article_dates_use_both_calendar_endpoints() -> None:
    older = normalize_chronology_text("100 BCE").time_start_bp
    younger = normalize_chronology_text("300 CE").time_start_bp
    assert (younger, older) == (1650, 2049)
    for accession in ("KU605068", "KU605069", "KU605070"):
        row = resolve_article_sample_evidence(accession)
        assert row is not None
        assert row.chronology_text == f"{younger}-{older} BP"
        assert "100 BCE-300 CE" in row.source_excerpt
    control = resolve_article_sample_evidence("KU605071")
    assert control is not None and control.chronology_text == "1250-1500 BP"


def test_palmyra_bridge_retains_two_treatments_and_source_calendar() -> None:
    raw = BRIDGE.read_bytes()
    metadata = json.loads(BRIDGE.with_name(BRIDGE.name + ".metadata.json").read_text())
    assert sha256(raw).hexdigest() == metadata["content_sha256"]
    rows = list(csv.DictReader(StringIO(raw.decode("utf-8"))))
    palm = [row for row in rows if row["paper_sample_label"] == "Palm143"]
    assert {(row["experiment_accession"], row["sample_accession"]) for row in palm} == {
        ("SRX1711548", "SAMN04631877"),
        ("SRX1711558", "SAMN04631967"),
    }
    assert {row["paper_age_text"] for row in palm} == {"100 BCE- 300 CE"}
    assert {row["chronology_text"] for row in palm} == {"1650-2049 BP"}
    assert {row["find_number"] for row in palm} == {"Pa604/138"}
