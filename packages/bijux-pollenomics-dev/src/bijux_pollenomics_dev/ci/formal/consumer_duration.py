"""Validate JUnit durations shared by comparison and advisory scheduling."""

from __future__ import annotations

import re
from xml.etree import ElementTree


def elapsed_seconds(case: ElementTree.Element) -> str:
    """Return an ASCII nonnegative decimal duration without rounding it."""
    value = case.get("time")
    if (
        value is None
        or len(value) > 40
        or re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value, flags=re.ASCII) is None
    ):
        raise ValueError("JUnit case duration is missing or invalid")
    return value
