from __future__ import annotations

from pathlib import Path

import pytest

from bijux_pollenomics.governance import (
    build_repository_docs_recovery_review,
    build_repository_docs_restoration_ledger,
    build_repository_docs_scope_validation,
    render_repository_docs_recovery_review_markdown,
    render_repository_docs_restoration_ledger_markdown,
    render_repository_docs_scope_validation_markdown,
)
from bijux_pollenomics.governance.repository_truth import documentation

from .support import (
    RepositoryTruthTestCase,
    require_mapping,
)


class RepositoryDocumentationTests(RepositoryTruthTestCase):
    def test_docs_recovery_surfaces_report_verified_replacements(
        self,
    ) -> None:
        ledger_payload = build_repository_docs_restoration_ledger(
            data_root=self.data_root,
            docs_root=self.docs_root,
            report_root=self.report_root,
        )
        scope_payload = build_repository_docs_scope_validation(
            data_root=self.data_root,
            docs_root=self.docs_root,
            report_root=self.report_root,
        )
        review_payload = build_repository_docs_recovery_review(
            data_root=self.data_root,
            docs_root=self.docs_root,
            report_root=self.report_root,
        )

        self.assertEqual(
            ledger_payload["schema_version"],
            "repository-docs-restoration-ledger.v1",
        )
        self.assertEqual(
            scope_payload["schema_version"],
            "repository-docs-scope-validation.v1",
        )
        self.assertEqual(
            review_payload["schema_version"],
            "repository-docs-recovery-review.v1",
        )
        self.assertEqual(ledger_payload["row_count"], 68)
        self.assertEqual(
            require_mapping(ledger_payload["status_counts"])["verified_replacement"], 68
        )
        self.assertEqual(
            require_mapping(ledger_payload["status_counts"])["replacement_incomplete"],
            0,
        )
        self.assertTrue(scope_payload["overall_ok"])
        self.assertEqual(
            review_payload["overall_posture"],
            "moving_toward_elegant_correctness",
        )
        self.assertIn(
            "# Repository docs restoration ledger",
            render_repository_docs_restoration_ledger_markdown(ledger_payload),
        )
        self.assertIn(
            "# Repository docs scope validation",
            render_repository_docs_scope_validation_markdown(scope_payload),
        )
        self.assertIn(
            "# Repository docs recovery review",
            render_repository_docs_recovery_review_markdown(review_payload),
        )


def test_scope_check_admits_visible_routes_and_rejects_hidden_examples(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "docs"
    root.mkdir()
    page = root / "index.md"
    target = root / "guide" / "index.md"
    target.parent.mkdir()
    target.write_text("# Reading guide\n")
    monkeypatch.setattr(
        documentation,
        "_docs_breadth_expectations",
        lambda: [
            {
                "section_key": "guide",
                "display_name": "Guide",
                "landing_path": "docs/index.md",
                "required_pages": ["docs/guide/index.md"],
                "required_link_snippets": ["guide/"],
                "required_topic_snippets": ["Source context"],
            }
        ],
    )

    def check(text: str) -> dict[str, object]:
        page.write_text(text)
        return build_repository_docs_scope_validation(
            data_root=tmp_path / "data", docs_root=root, report_root=root / "report"
        )

    visible = "# Source context\n\n[Reading guide](guide/)\n"
    assert check(visible)["overall_ok"] is True
    assert (
        check('<a href="guide/">Reading guide</a>\n\nSource context')["overall_ok"]
        is True
    )
    for hidden in (
        f"<!--\n{visible}-->",
        f"````markdown\n{visible}```\n{visible}````",
        f"<div hidden>\n{visible}</div>",
        visible.replace("(guide/)", "(guide/missing.md)"),
        visible.replace("(guide/)", "(https://example.com/guide/)"),
        '<a href="guide/"></a>\n\nSource context',
        visible.replace("(guide/)", "(guide/%00)"),
    ):
        assert check(hidden)["overall_ok"] is False
