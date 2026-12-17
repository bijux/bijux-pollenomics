"""Finite shared-withdrawal checks on retained and synthetic rosters."""

from collections import Counter
import csv
import hashlib
from itertools import combinations
import json
from pathlib import Path
import shutil

import pytest

from bijux_pollenomics_dev.source_completion.nordic import (
    shared_donor_withdrawal as subject,
)


def _item(name: str, *donors: str, scored: bool = False) -> subject.Candidate:
    return subject.Candidate(
        "DK",
        name,
        0,
        frozenset(donors),
        frozenset(subject.METHODS) if scored else frozenset(),
    )


def test_pruned_search_matches_full_shared_subsets_and_preserves_unscored() -> None:
    """A shared deletion is optimized jointly, with initial refusals excluded."""
    candidates = [
        _item("a", "one", "two", scored=True),
        _item("b", "one", "three", scored=True),
        _item("c", "two", "three", "four"),
        _item("d", "one"),
        _item("e"),
        _item("f", "one", "two", "three", "four", "five", "six"),
    ]
    sites = sorted(set().union(*(item.donors for item in candidates)))
    for budget in range(5):
        actual = subject.worst_shared_withdrawal(candidates, budget)
        exhaustive = max(
            subject.summarize(candidates, deleted)["newly_unsupported"]
            for size in range(budget + 1)
            for deleted in combinations(sites, size)
        )
        assert actual["status"] == "exact"
        assert actual["newly_unsupported"] == exhaustive
        attained = subject.summarize(candidates, actual["attaining_sites"])
        assert attained["newly_unsupported"] == exhaustive
        assert attained["initially_unsupported"] == 2
        assert all(
            item["post_withdrawal_whole_fold"] == "not_evaluated"
            and item["post_withdrawal_methods"] == "not_refit"
            for item in attained["targets"]
        )
    assert (
        subject.worst_shared_withdrawal(candidates, 4, max_sites=1)["status"]
        == "inconclusive"
    )
    assert subject.summarize(candidates, ["unlisted"])["withdrawn_not_in_rosters"] == [
        "unlisted"
    ]
    with pytest.raises(ValueError, match="search limit"):
        subject.worst_shared_withdrawal(candidates, 4, max_sites=25)
    with pytest.raises(ValueError, match="budget"):
        subject.worst_shared_withdrawal(candidates, True)


def test_retained_source_shared_and_country_withdrawals() -> None:
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    directory = root / "docs/report/regions/nordic/direct-pollen"
    candidates, site_country = subject.retained_population(directory)
    assert len(candidates) == 1637
    assert sum(len(item.donors) >= 2 for item in candidates) == 1543
    assert sum(bool(item.scored_methods) for item in candidates) == 1543
    for budget, expected in enumerate((26, 26, 61, 94), 1):
        result = subject.worst_shared_withdrawal(candidates, budget)
        assert result["status"] == "exact"
        assert len(result["attaining_sites"]) <= budget
        evaluated = subject.summarize(candidates, result["attaining_sites"])
        assert result["newly_unsupported"] == evaluated["newly_unsupported"] == expected
        assert (
            sum(
                item["newly_unsupported"] and bool(item["retained_scored_methods"])
                for item in evaluated["targets"]
            )
            <= expected
        )
    expected_country_losses = {
        "FI": {"NO": 182},
        "DK": {"NO": 26},
        "NO": {"FI": 32, "DK": 1},
    }
    for withdrawn_country, country_expected in expected_country_losses.items():
        removed = {
            site
            for site, country in site_country.items()
            if country == withdrawn_country
        }
        result = subject.summarize(candidates, removed)
        observed = Counter(
            item["country"] for item in result["targets"] if item["newly_unsupported"]
        )
        assert observed == country_expected


def test_source_encoding_and_header_refusals() -> None:
    assert subject._site("neotoma:site:123") == "neotoma:site:123"
    assert subject._site("123", allow_swedish_bare=True) == "neotoma:site:123"
    for value in ("123", "neotoma:site:0", "neotoma:site:01", "neotoma:site:+1"):
        with pytest.raises(ValueError):
            subject._site(value)
    for value in ("1;;2", ";1", "1;", "1;1"):
        with pytest.raises(ValueError):
            subject._bins(value)
    with pytest.raises(ValueError, match="header"):
        subject._csv(b"site_id,site_id\n1,2\n")


@pytest.mark.parametrize(
    "mutation", ["bare_non_swedish", "unknown_country", "duplicate_donor"]
)
def test_rebound_source_still_checks_declared_owners(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    """Rebinding synthetic file digests does not excuse owner inconsistency."""
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    source = root / "docs/report/regions/nordic/direct-pollen"
    for name in (
        "manifest.json",
        "cohort.csv",
        "training-sources.csv",
        "scores.csv",
        "predictions.csv",
        "predictions-DK.json",
        "predictions-FI.json",
        "predictions-NO.json",
    ):
        shutil.copy2(source / name, tmp_path / name)
    target = tmp_path / "training-sources.csv"
    with target.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        rows = list(reader)
    assert fields is not None
    foreign = next(row for row in rows if row["training_country"] == "FI")
    if mutation == "bare_non_swedish":
        foreign["site_id"] = foreign["site_id"].removeprefix("neotoma:site:")
    elif mutation == "unknown_country":
        foreign["training_country"] = "XX"
    else:
        foreign["site_id"] = "neotoma:site:1"
    with target.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    manifest_path = tmp_path / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["training_sources_sha256"] = hashlib.sha256(
        target.read_bytes()
    ).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(
        subject,
        "MANIFEST_SHA256",
        hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
    )
    with pytest.raises(ValueError):
        subject.retained_population(tmp_path)


def test_changed_source_digest_is_refused(tmp_path: Path) -> None:
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    source = root / "docs/report/regions/nordic/direct-pollen"
    shutil.copy2(source / "manifest.json", tmp_path / "manifest.json")
    (tmp_path / "cohort.csv").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="identity differs"):
        subject.retained_population(tmp_path)
