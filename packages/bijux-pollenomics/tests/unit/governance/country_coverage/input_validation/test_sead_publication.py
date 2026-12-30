"""Exercise published site ownership at the public ledger builder."""

from collections.abc import Mapping
from typing import cast

import pytest

from bijux_pollenomics.governance.country_coverage.constants import (
    SEAD_PUBLIC_SITES_PATH,
)

from ..fixtures import _build, _cell, _counts, _replace_input_document


def _swedish_features(document: Mapping[str, object]) -> list[dict[str, str]]:
    features = cast(list[dict[str, dict[str, str]]], document["features"])
    return [
        feature["properties"]
        for feature in features
        if feature["properties"]["country"] == "Sweden"
    ]


@pytest.mark.parametrize(
    ("mutation", "reason"),
    (
        ("duplicate", "duplicates site"),
        ("unknown", "extra=1"),
        ("uuid", "UUID or country mismatches=1"),
        ("country", "UUID or country mismatches=1"),
    ),
)
def test_sead_publication_refuses_same_count_mutations(
    monkeypatch: pytest.MonkeyPatch, mutation: str, reason: str
) -> None:
    def change(document: dict[str, object]) -> None:
        first, second = _swedish_features(document)[:2]
        if mutation == "duplicate":
            second.update(first)
        elif mutation == "unknown":
            second["record_id"] = "999999999"
        elif mutation == "uuid":
            second["site_uuid"] = "08e89410-fd91-4d6e-b54a-9870bfc44daa"
        else:
            second["country"] = "Norway"

    _replace_input_document(monkeypatch, SEAD_PUBLIC_SITES_PATH, change)
    with pytest.raises(ValueError, match=reason):
        _build()


def test_sead_site_subset_counts_only_its_own_age_claims(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    baseline = _build()
    before = _counts(_cell(baseline, "sead", "publication", "SE"))
    assert before["sites"] == 1925
    assert before["age_claims"] == 22643

    def remove_swedish_sites(document: dict[str, object]) -> None:
        features = cast(list[dict[str, dict[str, str]]], document["features"])
        document["features"] = [
            feature
            for feature in features
            if feature["properties"]["country"] != "Sweden"
        ]

    _replace_input_document(monkeypatch, SEAD_PUBLIC_SITES_PATH, remove_swedish_sites)
    subset = _build()
    sweden = _counts(_cell(subset, "sead", "publication", "SE"))
    assert sweden["sites"] == sweden["age_claims"] == 0
    assert _counts(_cell(subset, "sead", "publication", "NO")) == _counts(
        _cell(baseline, "sead", "publication", "NO")
    )
    assert (
        _counts(_cell(subset, "sead", "governed_assignment", "SE"))["age_claims"]
        == 22643
    )
