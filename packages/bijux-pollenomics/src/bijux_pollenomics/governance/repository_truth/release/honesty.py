"""Adversarial repository release-quality assessment."""

from __future__ import annotations

from pathlib import Path
from typing import cast

from ..metrics import SCORE_MAX
from .credibility import build_repository_credibility_dashboard
from .extensibility import build_repository_extension_review
from .sustainability import build_repository_output_sustainability_review


def build_repository_brutal_honesty_review(
    *,
    data_root: Path,
    docs_root: Path,
    report_root: Path,
) -> dict[str, object]:
    """Ask the harsh release questions instead of celebrating machinery count."""
    credibility = build_repository_credibility_dashboard(
        data_root=data_root,
        docs_root=docs_root,
        report_root=report_root,
    )
    sustainability = build_repository_output_sustainability_review(
        data_root=data_root,
        docs_root=docs_root,
        report_root=report_root,
    )
    extension = build_repository_extension_review(
        data_root=data_root,
        docs_root=docs_root,
        report_root=report_root,
    )
    extension_rows = {
        row["dimension_key"]: row
        for row in cast(list[dict[str, object]], extension["rows"])
    }
    credibility_rows = {
        row["dimension_key"]: row
        for row in cast(list[dict[str, object]], credibility["rows"])
    }
    checks = (
        ("more_elegant", credibility_rows["architecture_clarity"]),
        ("more_trustworthy", credibility_rows["extraction_completeness"]),
        ("more_extensible", extension_rows["global_extensibility"]),
        ("more_readable", credibility_rows["docs_usability"]),
        (
            "visible_publication_refusal",
            extension_rows["scientific_misread_resistance"],
        ),
    )
    rows: list[dict[str, object]] = [
        {
            "question_key": key,
            "score": row["score"],
            "answer": row["finding"],
            "evidence_anchors": row["evidence_anchors"],
        }
        for key, row in checks
    ]
    average_score = round(sum(cast(int, row["score"]) for row in rows) / len(rows), 2)
    sustainability_rows = cast(list[dict[str, object]], sustainability["rows"])
    return {
        "schema_version": "repository-brutal-honesty-review.v1",
        "overall_posture": (
            "harder_to_fool_yourself"
            if average_score >= 3.0
            else "still_too_easy_to_hide_behind_machinery"
        ),
        "average_score": average_score,
        "score_policy": "Higher editorial scores describe better-supported questions. This average confers no publication decision.",
        "rows": rows,
        "governance_note": sustainability_rows[1]["finding"],
    }


def render_repository_brutal_honesty_review_markdown(payload: dict[str, object]) -> str:
    lines = [
        "# Repository brutal honesty review",
        "",
        f"- Overall posture: `{payload['overall_posture']}`",
        f"- Average score: `{payload['average_score']}` / `{SCORE_MAX}`",
        f"- {payload.get('score_policy', 'This receipt predates the current evidence scoring policy.')}",
        f"- Governance note: {payload['governance_note']}",
        "",
        "| Question | Score | Answer |",
        "| --- | ---: | --- |",
    ]
    for row in cast(list[dict[str, object]], payload["rows"]):
        lines.append(f"| `{row['question_key']}` | {row['score']} | {row['answer']} |")
    return "\n".join(lines) + "\n"
