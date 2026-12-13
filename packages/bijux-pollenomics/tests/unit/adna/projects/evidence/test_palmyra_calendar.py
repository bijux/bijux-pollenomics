"""Preserve the author's calendar interval and its repository BP conversion."""

import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

import pytest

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


def test_palmyra_provenance_distinguishes_calendar_and_context() -> None:
    from bijux_pollenomics.adna.projects.evidence.chronology.audits.provenance import (
        _build_sample_chronology_provenance_rows,
    )

    rows = _build_sample_chronology_provenance_rows(
        ROOT / "data", project_accessions=("KU605068-KU605080", "SRP073444")
    )
    by_id = {row["repo_stable_sample_id"]: row for row in rows}
    for accession in ("ku605068", "ku605069", "ku605070"):
        row = by_id[f"ku605068-ku605080:{accession}"]
        assert row["published_wording"] == "100 BCE-300 CE"
        assert row["evidence_class"] == "archaeological_context_date"
        assert row["precision_posture"] == "contextual_interval"
        assert (
            row["temporal_semantics"]["comparability_posture"]
            == "numeric_interval_with_caveat"
        )
        assert (row["time_start_bp"], row["time_end_bp"]) == (1650, 2049)
    for sample in ("samn04631877", "samn04631967"):
        row = by_id[f"srp073444:{sample}"]
        assert row["published_wording"] == "100 BCE- 300 CE"
        assert row["precision_posture"] == "contextual_interval"
        assert (
            row["temporal_semantics"]["comparability_posture"]
            == "numeric_interval_with_caveat"
        )
        assert (row["time_start_bp"], row["time_end_bp"]) == (1650, 2049)


def test_palmyra_source_wording_refuses_changed_claim() -> None:
    from bijux_pollenomics.adna.projects.evidence.chronology.source_wording import (
        published_wording,
    )

    sample = "ku605068-ku605080:ku605068"
    with pytest.raises(ValueError, match="source wording changed"):
        published_wording(sample, "1650-2049 BP", "different source wording")
    assert (
        published_wording(sample, "1650-2050 BP", "100 BCE-300 CE") == "100 BCE-300 CE"
    )
    assert published_wording("unrelated", "1200 BP", "source") == "1200 BP"
