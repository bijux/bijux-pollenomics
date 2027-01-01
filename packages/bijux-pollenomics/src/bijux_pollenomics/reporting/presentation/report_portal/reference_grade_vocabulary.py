"""Recognize the bounded vocabulary for reference-grade claims."""

import re

_REFERENCE_GRADE = re.compile(
    r"reference(?:[ \t]+|[-\u2010-\u2014])grade", re.IGNORECASE
)


def contains_reference_grade(text: str) -> bool:
    """Recognize reviewed separator variants without interpreting their meaning."""
    return bool(_REFERENCE_GRADE.search(text))
