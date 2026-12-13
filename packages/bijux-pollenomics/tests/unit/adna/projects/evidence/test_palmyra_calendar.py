"""Preserve the author's calendar interval and its repository BP conversion."""

import csv
from dataclasses import replace
import gzip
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
    assert (
        metadata["source_archive_sha256"]
        == "53a13186de7bdee427adce5d88d06ad14614c84719e6790dc7d86fd205e4fc1f"
    )
    assert metadata["source_archive_member"] == "MEN-17-300-s001.docx"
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
        assert row["published_wording"] == "100 BCE – 300 CE"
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


def test_palmyra_article_wording_matches_retained_blob() -> None:
    article = (
        ROOT
        / "data/adna/governance/source_library/papers/10.1111-1755-0998.12551/article.html.gz"
    )
    raw = article.read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "2b783acff6af3e3a4be315334962370042a51d758d52312785a0a9a13bc563d1"
    )
    assert "Palmyra, Syria (100 BCE – 300 CE)" in gzip.decompress(raw).decode("utf-8")


def test_palmyra_wording_refuses_an_unmatched_conversion() -> None:
    from bijux_pollenomics.adna.projects.evidence.chronology.source_wording import (
        published_wording,
    )

    with pytest.raises(ValueError, match="converted interval"):
        published_wording("ku605068-ku605080:ku605068", "1650-2050 BP", 1650, 2050)
    assert published_wording("unrelated", "1200 BP", 1200, 1200) == "1200 BP"


def test_palmyra_consumer_refuses_a_changed_source_conversion() -> None:
    from bijux_pollenomics.adna.projects.evidence.chronology import (
        build_project_sample_chronology_rows,
    )
    from bijux_pollenomics.adna.projects.evidence.chronology.semantics import (
        _temporal_semantics_for_chronology_row,
    )

    rows = build_project_sample_chronology_rows(ROOT / "data", "KU605068-KU605080")
    row = next(r for r in rows if r.repo_stable_sample_id.endswith(":ku605068"))
    with pytest.raises(ValueError, match="converted interval"):
        _temporal_semantics_for_chronology_row(
            replace(row, chronology_text="1650-2050 BP")
        )
    with pytest.raises(ValueError, match="converted interval"):
        _temporal_semantics_for_chronology_row(replace(row, time_end_bp=2050))


def test_palmyra_consumer_refuses_missing_text_with_numeric_bounds() -> None:
    from bijux_pollenomics.adna.projects.evidence.chronology import (
        build_project_sample_chronology_rows,
    )
    from bijux_pollenomics.adna.projects.evidence.chronology.semantics import (
        _temporal_semantics_for_chronology_row,
    )

    rows = build_project_sample_chronology_rows(ROOT / "data", "KU605068-KU605080")
    row = next(r for r in rows if r.repo_stable_sample_id.endswith(":ku605068"))
    with pytest.raises(ValueError, match="converted interval"):
        _temporal_semantics_for_chronology_row(replace(row, chronology_text=""))


def test_normalized_camel_samples_preserve_source_calendar_without_widening_roster() -> (
    None
):
    from bijux_pollenomics.adna.workflow.normalization import (
        build_species_normalization_bundle,
    )

    bundle = build_species_normalization_bundle("Camelus dromedarius")
    rows = {
        row.archive_native_sample_id: row
        for row in bundle.sample_records
        if row.archive_native_sample_id in {"KU605068", "KU605069", "KU605070"}
    }
    assert set(rows) == {"KU605068", "KU605069", "KU605070"}
    for row in rows.values():
        assert row.full_date == "100 BCE – 300 CE"
        assert row.chronology.original_text == "100 BCE – 300 CE"
        assert (row.chronology.time_start_bp, row.chronology.time_end_bp) == (
            1650,
            2049,
        )
        assert row.chronology.precision_posture == "contextual_interval"
    admitted = {row.archive_native_sample_id for row in bundle.sample_records}
    assert not admitted.intersection({"SAMN04631877", "SAMN04631967"})
