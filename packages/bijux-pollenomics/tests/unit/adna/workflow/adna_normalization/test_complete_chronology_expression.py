"""Exercise complete source expressions through chronology normalization."""

from __future__ import annotations

import pytest

from bijux_pollenomics.adna.domain.chronology_epoch import source_bound_chronology_epoch
from bijux_pollenomics.adna.projects.evidence.chronology.resolution import (
    _resolve_chronology_source,
)
from bijux_pollenomics.adna.workflow.normalization.chronology import (
    normalize_chronology_text,
)
from tests.unit.adna.projects.evidence.chronology.test_elapsed_age_evidence import (
    _master,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("date: 20 - 50 BP", (20, 50)),
        ("(20 - 50 BP)", (20, 50)),
        ("[20-50 BP]", (20, 50)),
        ("ca. (20-50 BP)", (20, 50)),
        ("about 20-50 BP", (20, 50)),
        ("20-50 BP", (20, 50)),
        ("0 BP", (0, 0)),
        ("100 BCE", (2049, 2049)),
        ("1950 CE", (0, 0)),
        ("30 cal CE", (1920, 1920)),
        ("30-40 cal CE", (1910, 1920)),
        ("30 cal BCE", (1979, 1979)),
    ],
)
def test_supported_complete_expressions(text: str, expected: tuple[int, int]) -> None:
    result = normalize_chronology_text(text)
    assert (result.time_start_bp, result.time_end_bp) == expected
    assert result.original_text == text


@pytest.mark.parametrize(
    "text",
    [
        "1200 BPx",
        "100 BCEfoo",
        "100 CEfoo",
        "100 cal BCEfoo",
        "30 cal CEfoo",
        "100,000 BP",
        "42.5 BP",
        "1000–500 BCE",
        "date: <100 BP",
        "[20-50 BP)",
        "(20-50 BP]",
        "20-50 BP)",
        "(20-50 BP",
        "100 BCE or 200 BCE",
        "100 BCE / 200 BCE",
        "0 CE",
        "0 BCE",
        "0-1 CE",
        "1-0 BCE",
    ],
)
def test_unsupported_numeric_expression_cannot_become_a_point(text: str) -> None:
    result = normalize_chronology_text(text)
    assert result.time_start_bp is None and result.time_end_bp is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("date: 20 - 50 BP", (20, 50)),
        ("1200 BPx", (None, None)),
        ("100 BCEfoo", (None, None)),
        ("100 cal BCEfoo", (None, None)),
        ("30 cal CEfoo", (None, None)),
        ("100 BCE or 200 BCE", (None, None)),
        ("date: <100 BP", (None, None)),
    ],
)
def test_source_owned_consumer_receives_complete_expression(
    text: str, expected: tuple[int | None, int | None]
) -> None:
    with source_bound_chronology_epoch():
        result = _resolve_chronology_source(
            master_row=_master(text), site_row=None, dating_basis="unknown"
        )
    assert (result.time_start_bp, result.time_end_bp) == expected
