"""Compact summaries preserve the retained population and scientific refusals."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.neotoma_screen_summary import (
    summary_bytes,
)

REPOSITORY = Path(__file__).resolve().parents[4]
REPORT = REPOSITORY / "docs/report/source-relations/neotoma/pollen-screen"


@pytest.fixture(scope="module")
def screen() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads((REPORT / "report.json").read_bytes()))


def test_retained_compact_summary_reproduces_exact_bytes(
    screen: dict[str, Any],
) -> None:
    assert summary_bytes(screen) == (REPORT / "summary.json").read_bytes()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("lra_accepted_samples", 1),
        ("lra_accepted_samples", False),
        ("executable_request", {"sample_id": "invented"}),
        ("claims_not_made", []),
        ("screen_status", "accepted"),
    ],
)
def test_summary_refuses_admission_or_missing_scope(
    screen: dict[str, Any], field: str, value: Any
) -> None:
    changed = {**screen, field: value}
    with pytest.raises(ValueError, match="refusal-only"):
        summary_bytes(changed)


def test_summary_refuses_changed_candidate_digest(screen: dict[str, Any]) -> None:
    changed = {**screen, "candidate_sample_ids_sha256": "0" * 64}
    with pytest.raises(ValueError, match="population identity"):
        summary_bytes(changed)


def test_summary_refuses_lost_sample_decision(screen: dict[str, Any]) -> None:
    changed = {**screen, "sample_decisions": screen["sample_decisions"][1:]}
    with pytest.raises(ValueError, match="denominators|candidate IDs"):
        summary_bytes(changed)


def test_summary_refuses_changed_country_population(screen: dict[str, Any]) -> None:
    changed = {
        **screen,
        "country_denominators": copy.deepcopy(screen["country_denominators"]),
    }
    changed["country_denominators"]["SE"]["samples"] += 1
    with pytest.raises(ValueError, match="denominators"):
        summary_bytes(changed)


def test_summary_refuses_country_vector_swaps_with_unchanged_totals(
    screen: dict[str, Any],
) -> None:
    changed = copy.deepcopy(screen)
    countries = changed["country_denominators"]
    for field in ("samples", "screen_candidate_samples", "screen_refused_samples"):
        countries["SE"][field], countries["DK"][field] = (
            countries["DK"][field],
            countries["SE"][field],
        )
    with pytest.raises(ValueError, match="country"):
        summary_bytes(changed)


def test_summary_refuses_negative_country_totals_even_when_sum_is_preserved(
    screen: dict[str, Any],
) -> None:
    changed = copy.deepcopy(screen)
    countries = changed["country_denominators"]
    original = countries["DK"]["samples"]
    countries["DK"]["samples"] = -1
    countries["SE"]["samples"] += original + 1
    with pytest.raises(ValueError, match="country|denominator"):
        summary_bytes(changed)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("normalized_build_id", ""),
        ("source_snapshot_id", " "),
        ("raw_manifest_sha256", None),
        ("normalized_manifest_sha256", "0" * 63),
    ],
)
def test_summary_refuses_unusable_source_identities(
    screen: dict[str, Any], field: str, value: object
) -> None:
    changed = {**screen, field: value}
    with pytest.raises(ValueError, match="source identit"):
        summary_bytes(changed)


def test_summary_requires_nonblank_refused_sample_identity_and_country(
    screen: dict[str, Any],
) -> None:
    changed = copy.deepcopy(screen)
    refused = next(
        row for row in changed["sample_decisions"] if row["screen_status"] == "refused"
    )
    refused["sample_id"] = ""
    with pytest.raises(ValueError, match="sample|candidate"):
        summary_bytes(changed)
    changed = copy.deepcopy(screen)
    refused = next(
        row for row in changed["sample_decisions"] if row["screen_status"] == "refused"
    )
    del refused["country_code"]
    with pytest.raises(ValueError, match="country"):
        summary_bytes(changed)


@pytest.mark.parametrize(
    "identity",
    [
        "neotoma:sample:01",
        "neotoma:sample:1_2",
        "neotoma:sample:１２",
        "neotoma:sample:1 ",
    ],
)
def test_summary_refuses_noncanonical_refused_sample_identity(
    screen: dict[str, Any], identity: str
) -> None:
    changed = copy.deepcopy(screen)
    refused = next(
        row for row in changed["sample_decisions"] if row["screen_status"] == "refused"
    )
    refused["sample_id"] = identity
    with pytest.raises(ValueError, match="sample|candidate"):
        summary_bytes(changed)
