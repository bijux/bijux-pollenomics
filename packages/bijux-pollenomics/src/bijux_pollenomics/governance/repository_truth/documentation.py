"""Repository documentation restoration and scope assessments."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import cast

from .documentation_visibility import inspect_landing
from .metrics import _docs_breadth_expectations, _docs_restoration_expectations

__all__ = [
    "build_repository_docs_restoration_ledger",
    "build_repository_docs_scope_validation",
    "render_repository_docs_restoration_ledger_markdown",
    "render_repository_docs_scope_validation_markdown",
]


def _required_text(row: Mapping[str, object], field: str) -> str:
    value = row[field]
    if not isinstance(value, str):
        raise ValueError(f"Documentation {field} must be text")
    return value


def _required_texts(row: Mapping[str, object], field: str) -> list[str]:
    value = row[field]
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"Documentation {field} must be a list of text")
    return cast(list[str], value)


def _required_rows(payload: Mapping[str, object]) -> list[dict[str, object]]:
    value = payload["rows"]
    if not isinstance(value, list) or not all(
        isinstance(row, dict) and all(isinstance(key, str) for key in row)
        for row in value
    ):
        raise ValueError("Documentation rows must be records")
    return cast(list[dict[str, object]], value)


def _required_status_counts(payload: Mapping[str, object]) -> dict[str, int]:
    value = payload["status_counts"]
    if not isinstance(value, dict) or not all(
        isinstance(key, str) and isinstance(count, int) and not isinstance(count, bool)
        for key, count in value.items()
    ):
        raise ValueError("Documentation status counts must be integers")
    return cast(dict[str, int], value)


def build_repository_docs_restoration_ledger(
    *,
    data_root: Path,
    docs_root: Path,
    report_root: Path,
) -> dict[str, object]:
    """Track how missing origin/main docs pages were restored or merged."""
    _ = data_root
    _ = report_root
    rows = []
    repo_root = docs_root.parent
    for row in _docs_restoration_expectations():
        current_path = repo_root / _required_text(row, "current_path")
        missing_snippets: list[str] = []
        if current_path.exists():
            text = current_path.read_text(encoding="utf-8")
            missing_snippets = [
                snippet
                for snippet in _required_texts(row, "required_snippets")
                if snippet not in text
            ]
        status = (
            "verified_replacement"
            if current_path.exists() and not missing_snippets
            else "replacement_incomplete"
        )
        notes = _required_text(row, "rationale")
        if missing_snippets:
            notes += "; missing anchors: " + ", ".join(
                f"`{snippet}`" for snippet in missing_snippets
            )
        rows.append(
            {
                "legacy_path": row["legacy_path"],
                "decision": row["decision"],
                "current_path": row["current_path"],
                "status": status,
                "notes": notes,
            }
        )
    decision_counts = {
        "restored": sum(1 for row in rows if row["decision"] == "restored"),
        "merged": sum(1 for row in rows if row["decision"] == "merged"),
        "retired_with_replacement": sum(
            1 for row in rows if row["decision"] == "retired_with_replacement"
        ),
    }
    status_counts = {
        "verified_replacement": sum(
            1 for row in rows if row["status"] == "verified_replacement"
        ),
        "replacement_incomplete": sum(
            1 for row in rows if row["status"] == "replacement_incomplete"
        ),
    }
    return {
        "schema_version": "repository-docs-restoration-ledger.v1",
        "rule": (
            "missing origin/main handbook pages must be restored, merged, or retired only with a verified replacement"
        ),
        "row_count": len(rows),
        "decision_counts": decision_counts,
        "status_counts": status_counts,
        "rows": rows,
    }


def render_repository_docs_restoration_ledger_markdown(
    payload: dict[str, object],
) -> str:
    counts = _required_status_counts(payload)
    lines = [
        "# Repository docs restoration ledger",
        "",
        f"- Rule: {payload['rule']}",
        f"- Ledger rows: `{payload['row_count']}`",
        f"- Verified replacements: `{counts['verified_replacement']}`",
        f"- Replacement gaps: `{counts['replacement_incomplete']}`",
        "",
        "| Legacy page | Decision | Current replacement | Status |",
        "| --- | --- | --- | --- |",
    ]
    for row in _required_rows(payload):
        lines.append(
            f"| `{row['legacy_path']}` | `{row['decision']}` | `{row['current_path']}` | `{row['status']}` |"
        )
    return "\n".join(lines) + "\n"


def build_repository_docs_scope_validation(
    *,
    data_root: Path,
    docs_root: Path,
    report_root: Path,
) -> dict[str, object]:
    """Check visible handbook topics and resolvable local index routes."""
    _ = data_root
    _ = report_root
    repo_root = docs_root.parent
    rows = []
    for row in _docs_breadth_expectations():
        landing_path = repo_root / _required_text(row, "landing_path")
        landing_text = (
            landing_path.read_text(encoding="utf-8") if landing_path.exists() else ""
        )
        visible_text, destinations = inspect_landing(
            landing_text, landing_path, docs_root
        )
        missing_pages = [
            path
            for path in _required_texts(row, "required_pages")
            if not (repo_root / path).is_file()
        ]
        missing_links = [
            snippet
            for snippet in _required_texts(row, "required_link_snippets")
            if not any(
                target.startswith(snippet)
                if snippet.endswith("/")
                else target == snippet
                for target in destinations
            )
        ]
        missing_snippets = [
            snippet
            for snippet in _required_texts(row, "required_topic_snippets")
            if snippet not in visible_text
        ]
        overall_ok = not missing_pages and not missing_links and not missing_snippets
        rows.append(
            {
                "section_key": row["section_key"],
                "display_name": row["display_name"],
                "landing_path": row["landing_path"],
                "required_page_count": len(_required_texts(row, "required_pages")),
                "missing_pages": missing_pages,
                "missing_links": missing_links,
                "missing_topic_snippets": missing_snippets,
                "overall_ok": overall_ok,
            }
        )
    return {
        "schema_version": "repository-docs-scope-validation.v1",
        "rule": (
            "no docs rewrite may destroy breadth in 01, 02, or 03 unless an equally informative replacement is already present and linked"
        ),
        "overall_ok": all(bool(row["overall_ok"]) for row in rows),
        "rows": rows,
    }


def render_repository_docs_scope_validation_markdown(payload: dict[str, object]) -> str:
    lines = [
        "# Repository docs scope validation",
        "",
        f"- Rule: {payload['rule']}",
        f"- Overall ok: `{str(payload['overall_ok']).lower()}`",
        "",
        "| Section | Landing | Required pages | Missing pages | Missing links |",
        "| --- | --- | ---: | --- | --- |",
    ]
    for row in _required_rows(payload):
        lines.append(
            f"| {row['display_name']} | `{row['landing_path']}` | {row['required_page_count']} | "
            f"{', '.join(f'`{path}`' for path in _required_texts(row, 'missing_pages')) or '`none`'} | "
            f"{', '.join(f'`{path}`' for path in _required_texts(row, 'missing_links')) or '`none`'} |"
        )
    return "\n".join(lines) + "\n"
