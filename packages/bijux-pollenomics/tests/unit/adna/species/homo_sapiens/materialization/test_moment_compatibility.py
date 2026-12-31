from __future__ import annotations

import csv
from fractions import Fraction
import json
import os
from pathlib import Path
import re

import pytest

from bijux_pollenomics.adna.species.homo_sapiens.materialization.chronology import (
    AadrChronologyEvidence,
    prepare_aadr_chronology_evidence,
)
from bijux_pollenomics.adna.species.homo_sapiens.materialization.date_methods import (
    classify_aadr_date_method,
)
from bijux_pollenomics.adna.species.homo_sapiens.materialization.moment_compatibility import (
    _moment_bound,
    screen_date_moments,
    screen_reconciled_date_moments,
)
from bijux_pollenomics.adna.species.homo_sapiens.materialization.reconciliation import (
    reconcile_aadr_panels,
)

from .test_reconciliation import _table


def _evidence(
    full_date: str,
    mean: str = "6384",
    std: str = "46",
    method: str = "Direct: IntCal20",
) -> AadrChronologyEvidence:
    return prepare_aadr_chronology_evidence(
        date_method=classify_aadr_date_method(method),
        date_mean_bp_raw=mean,
        date_stddev_bp_raw=std,
        full_date_raw=full_date,
    )


def test_retained_danish_witness_is_only_conditional() -> None:
    result = screen_date_moments(
        _evidence("3700-3632 calBCE (5616±34 BP, UCIAMS-243275)")
    )
    assert result.interval_bp == (5581, 5649)
    assert result.mass_upper_bound == Fraction(2209, 538033)
    assert result.status == "conditional_flag"
    assert result.reason == "same_law_and_coverage_unverified"


def test_cross_era_and_exact_threshold() -> None:
    result = screen_date_moments(_evidence("1 calBCE-1 calCE", mean="1949", std="0"))
    assert result.interval_bp == (1949, 1950)
    assert result.status == "not_flagged"
    assert _moment_bound(Fraction(1), Fraction(19)) == Fraction(19, 20)
    assert _moment_bound(Fraction(1), Fraction(189, 10)) < Fraction(19, 20)
    assert _moment_bound(Fraction(1), Fraction(191, 10)) > Fraction(19, 20)


@pytest.mark.parametrize(
    ("mean", "closed_endpoint", "direction"), [("1945", 1947, 1), ("1954", 1952, -1)]
)
def test_both_calendar_tails_attain_the_conditional_bound(
    mean: str, closed_endpoint: int, direction: int
) -> None:
    result = screen_date_moments(_evidence("1 calBCE-1 calCE", mean=mean, std="3"))
    assert result.distance == 1
    assert result.stddev_upper_bound == 4
    assert result.status == "conditional_flag"
    assert result.mass_upper_bound == Fraction(16, 17)

    moved_mean = int(mean) + direction
    atoms = (
        (closed_endpoint, Fraction(16, 17)),
        (moved_mean - 16 * direction, Fraction(1, 17)),
    )
    assert sum(probability * age for age, probability in atoms) == moved_mean
    assert (
        sum(probability * (age - moved_mean) ** 2 for age, probability in atoms) == 16
    )
    assert (
        sum(probability for age, probability in atoms if 1947 <= age <= 1952)
        == result.mass_upper_bound
    )

    touching = screen_date_moments(
        _evidence("1 calBCE-1 calCE", mean=str(moved_mean), std="0")
    )
    assert touching.distance == 0
    assert touching.mass_upper_bound == 1
    assert touching.status == "not_flagged"


@pytest.mark.parametrize(
    ("date", "mean", "std", "method"),
    [
        ("", "10", "1", "Direct: IntCal20"),
        ("1-2 calCE", "", "1", "Direct: IntCal20"),
        ("1-2 calCE", "10", "-1", "Direct: IntCal20"),
        ("1-2 calCE", "10", "1", "Direct: unknown"),
        ("2 calCE-1 calBCE", "10", "1", "Direct: IntCal20"),
        ("0-1 calCE", "10", "1", "Direct: IntCal20"),
    ],
)
def test_unavailable_or_ambiguous_evidence_is_unresolved(
    date: str, mean: str, std: str, method: str
) -> None:
    assert (
        screen_date_moments(_evidence(date, mean, std, method)).status == "unresolved"
    )


def test_conflicting_panels_refused_by_real_reconciler(tmp_path: Path) -> None:
    first = _table(
        tmp_path,
        "ho",
        [("ID", "Direct: IntCal20", "6384", "46", "3700-3632 calBCE", "59", "18")],
    )
    second = _table(
        tmp_path,
        "1240k",
        [("ID", "Direct: IntCal20", "6300", "46", "3700-3632 calBCE", "59", "18")],
    )
    [record] = reconcile_aadr_panels((first, second)).records
    assert (
        screen_reconciled_date_moments(record).reason
        == "conflicting_or_missing_panel_chronology"
    )


def test_retained_323_id_screen_agrees_with_audit() -> None:
    source = os.environ.get("BIJUX_AADR_MOMENT_SOURCE")
    if not source:
        pytest.skip("set BIJUX_AADR_MOMENT_SOURCE to verified retained source snapshot")
    root = Path(source)
    snapshot = root / "snapshot"
    expected = json.loads((root / "expected.json").read_text())
    countries = {"Denmark", "Sweden", "Norway", "Finland"}
    panels = []
    for path in (
        "data/aadr/v66/1240k/v66.1240K.aadr.PUB.anno",
        "data/aadr/v66/ho/v66.HO.aadr.PUB.anno",
    ):
        with (snapshot / path).open(encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle, delimiter="\t")
            next(reader)
            panels.append(
                {r[0]: (r[16], r[9:13]) for r in reader if r[16] in countries}
            )
    published = {}
    for country in countries:
        name = country.lower()
        with (
            snapshot / f"docs/report/countries/{name}/{name}_aadr_v66_samples.csv"
        ).open(encoding="utf-8", newline="") as handle:
            published.update({r["genetic_id"]: r for r in csv.DictReader(handle)})
    checked = set()
    flagged = set()
    syntax = re.compile(
        r"([1-9][0-9]*)-([1-9][0-9]*) cal(BCE|CE) \(([1-9][0-9]*)±([1-9][0-9]*) BP, ([^()]+)\)"
    )
    for key, (country, fields) in panels[1].items():
        if (
            key not in published
            or panels[0].get(key) != (country, fields)
            or fields[0] != "Direct: IntCal20"
        ):
            continue
        match = syntax.fullmatch(fields[3])
        if (
            not match
            or not all(value.isdigit() for value in fields[1:3])
            or (match[3] == "CE" and int(match[2]) > 1950)
        ):
            continue
        record = published[key]
        if not record["time_start_bp"] or not record["time_end_bp"]:
            continue
        result = screen_date_moments(
            _evidence(fields[3], fields[1], fields[2], fields[0])
        )
        assert result.status != "unresolved"
        checked.add(key)
        if result.status == "conditional_flag":
            flagged.add(key)
    assert len(checked) == 323
    assert flagged == {row["id"] for row in expected["witnesses"]}
    assert len(flagged) == 93


def test_extreme_numeric_tokens_are_unresolved() -> None:
    for value in ("1e-9999999", "1e9999999"):
        assert screen_date_moments(_evidence("1-2 calCE", value)).status == "unresolved"
