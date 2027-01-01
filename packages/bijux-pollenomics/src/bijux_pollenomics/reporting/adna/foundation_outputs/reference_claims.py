"""Identify unqualified reference-grade statements in publication documentation."""

from __future__ import annotations

import re
from pathlib import Path

from ...presentation.report_portal.scientific_accounts import load_routes

_REFERENCE_GRADE = re.compile(
    r"reference(?:[ \t]+|[-\u2010-\u2014])grade", re.IGNORECASE
)


def reference_grade_findings(docs_root: Path) -> list[str]:
    """Accept only exact context declarations owned by the matching reader route.

    A declaration describes a reviewed denial, quotation, policy, or future
    requirement. Its digest and exact rendering bind the review to that text;
    neither proves its meaning. New or changed declarations require substantive
    scientific review. Every other occurrence remains an unresolved claim.
    """
    routes = load_routes()
    findings: list[str] = []
    for path in sorted(docs_root.rglob("*.md")):
        if not path.is_file():
            continue
        relative = path.relative_to(docs_root).as_posix()
        route = routes.get("docs/" + relative)
        allowed = set()
        if route is not None and route.qualification is not None:
            allowed = {
                f"**{label}.** {text}"
                for label, _kind, text in route.qualification.reference_grade_contexts
            }
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), 1
        ):
            if _REFERENCE_GRADE.search(line) and line not in allowed:
                findings.append(f"{relative}:{line_number}")
    return findings
