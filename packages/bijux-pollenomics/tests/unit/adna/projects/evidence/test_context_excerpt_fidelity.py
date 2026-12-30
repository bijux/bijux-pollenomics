"""Article context must not claim an unverified verbatim quotation or date."""

from bijux_pollenomics.adna.projects.evidence.sites import (
    resolve_project_context_site_evidence,
)


def test_shortened_dog_and_pig_article_contexts_are_not_exact_quotes() -> None:
    for project in ("SRS1407451", "PRJEB30282"):
        (row,) = resolve_project_context_site_evidence(project)
        assert row.source_support_status == "article_context_paraphrase"
        assert row.exact_source_text == ""
        assert "quote" not in row.source_artifact_kind
        assert row.source_locator
        assert row.paper_doi
        assert row.interpretation_note
        assert row.time_start_bp is None and row.time_end_bp is None


def test_distinct_unchanged_archive_evidence_retains_its_declared_status() -> None:
    (row,) = resolve_project_context_site_evidence("PRJNA705960")
    assert row.source_support_status == "archive_description_quote"
    assert row.exact_source_text
