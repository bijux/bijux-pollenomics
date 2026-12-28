"""Reconcile KRAG source owners, exact points and literal denominators."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.core.calendar_support import SIGNED_CALENDAR_PROFILE
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.chronology_membership import (
    reconcile_krageholm_chronology,
    reconcile_krageholm_model_panel,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    PROTOCOL,
    SOURCES,
    WINDOW,
    read_contributions,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.window_checks import (
    check_point_windows,
    point_ownership,
    signed_calendar_point,
)

ROOT = Path(__file__).resolve().parents[6]


@pytest.fixture(scope="module")
def krag_source() -> tuple[dict[str, Any], dict[str, int]]:
    identity = json.loads((ROOT / PROTOCOL).read_bytes())["identities"]["KRAG"]
    source = (
        ROOT / "data/neotoma/raw/neotoma_pollen_dataset_downloads" / SOURCES["KRAG"][0]
    )
    with source.open("rb") as stream:
        raw = json.load(stream, parse_float=Decimal)
    (site,) = [
        row
        for row in raw["rows"]
        if row["site"]["dataset"]["datasetid"] == identity["dataset_id"]
    ]
    return {"rows": [site]}, identity


def _samples(raw: dict[str, Any]) -> list[dict[str, Any]]:
    samples: list[dict[str, Any]] = raw["rows"][0]["site"]["collectionunit"]["dataset"][
        "samples"
    ]
    return samples


def test_source_population_and_denominator_by_exact_owner() -> None:
    report = read_contributions(
        ROOT, sites=("KRAG",), include_krageholm_chronology=True
    )["sites"]["KRAG"]
    account = report["chronology_membership"]
    rows = account["owners"]
    assert len(rows) == len({row["analysis_unit_id"] for row in rows}) == 96
    assert account["identity"] == {
        "site_id": 3204,
        "dataset_id": 23013,
        "collection_unit_id": 16622,
        "chronology_id": 13366,
    }
    point = [row for row in rows if row["point_status"] == "selected"]
    overlap = [row for row in rows if row["marginal_status"] == "overlap"]
    assert [row["sample_id"] for row in point] == list(range(233252, 233256))
    assert [row["sample_id"] for row in overlap] == list(range(233248, 233260))
    assert Counter(row["marginal_status"] for row in rows) == {
        "outside": 84,
        "overlap": 12,
    }
    assert account["marginal_boundary_owner_ids"] == []
    panel = account["conditional_model_panel"]
    assert [
        (row["sample_id"], row["analysis_unit_id"]) for row in panel["members"]
    ] == [(row["sample_id"], row["analysis_unit_id"]) for row in point]
    assert panel["projected_counts"] == [506, 36]
    assert (
        panel["reported_pollen_N"],
        panel["projected_panel_N"],
        panel["nonpanel_literal_pollen_N"],
    ) == (3973, 542, 3431)
    assert [
        sum(row["pollen_row_count"] for row in cohort)
        for cohort in (rows, point, overlap)
    ] == [2803, 151, 422]
    assert [
        sum(row["non_pollen_row_count"] for row in cohort)
        for cohort in (rows, point, overlap)
    ] == [622, 32, 93]
    assert [
        sum(row["pollen_N"] for row in cohort) for cohort in (rows, point, overlap)
    ] == [87713, 3973, 11764]
    assert report["full_pollen_N"] == 3973
    assert (
        account["model_admission"] == "not_established_by_native_age_and_count_review"
    )
    assert account["exact_checks"] == {
        "point_owner_window_decisions": 0,
        "marginal_owner_decisions": 0,
    }


@pytest.mark.parametrize(
    ("value", "convention", "epoch_ce", "expected"),
    [
        (0, SIGNED_CALENDAR_PROFILE, 1950, ("assigned", "0-100 BP")),
        (
            Decimal("99.9999999999999999999"),
            SIGNED_CALENDAR_PROFILE,
            1950,
            ("assigned", "0-100 BP"),
        ),
        (100, SIGNED_CALENDAR_PROFILE, 1950, ("assigned", "100-350 BP")),
        (1850, "calendar_year_ce", 1950, ("assigned", "100-350 BP")),
        (350, SIGNED_CALENDAR_PROFILE, 1950, ("assigned", "350-700 BP")),
        (1600, "calendar_year_ce", 1950, ("assigned", "350-700 BP")),
        (2700, SIGNED_CALENDAR_PROFILE, 1950, ("assigned", "2700-3200 BP")),
        (3200, SIGNED_CALENDAR_PROFILE, 1950, ("assigned", "3200-3700 BP")),
        (-1, SIGNED_CALENDAR_PROFILE, 1950, ("younger_than_grid", None)),
        (11700, SIGNED_CALENDAR_PROFILE, 1950, ("older_than_grid", None)),
        (None, SIGNED_CALENDAR_PROFILE, 1950, ("refused", None)),
        (100, "radiocarbon_years_bp", 1950, ("refused", None)),
        (100, SIGNED_CALENDAR_PROFILE, 2000, ("refused", None)),
        (100, SIGNED_CALENDAR_PROFILE, 1950.0, ("refused", None)),
        (True, SIGNED_CALENDAR_PROFILE, 1950, ("refused", None)),
        (100.0, SIGNED_CALENDAR_PROFILE, 1950, ("refused", None)),
    ],
)
def test_exact_point_boundary_basis(
    value: object, convention: str, epoch_ce: object, expected: tuple[str, str | None]
) -> None:
    assert (
        point_ownership(
            signed_calendar_point(value, convention=convention, epoch_ce=epoch_ce)
        )
        == expected
    )


def test_krag_landclim_point_ownership_with_compiled_checker() -> None:
    checker = os.environ.get("BIJUX_LRA_AGE_CHECKER")
    if checker is None:
        pytest.skip("Compiled Lean point checker was not selected")
    account = read_contributions(
        ROOT,
        sites=("KRAG",),
        include_krageholm_chronology=True,
        krageholm_point_checker=Path(checker),
    )["sites"]["KRAG"]["chronology_membership"]
    assert len(account["owners"]) == 96
    assert account["exact_checks"]["point_owner_window_decisions"] == 2400
    assert (
        sum(row["landclim_window"] == "2700-3200 BP" for row in account["owners"]) == 4
    )
    for value, expected in (
        (-1, None),
        (100, "100-350 BP"),
        (350, "350-700 BP"),
        (11700, None),
    ):
        point = signed_calendar_point(
            value, convention=SIGNED_CALENDAR_PROFILE, epoch_ce=1950
        )
        assert point is not None
        assert check_point_windows(Path(checker), [(point, expected)]) == 25
    never_selected = signed_calendar_point(
        11700, convention=SIGNED_CALENDAR_PROFILE, epoch_ce=1950
    )
    assert never_selected is not None
    with pytest.raises(ValueError, match="refused the window evidence"):
        check_point_windows(Path(checker), [(never_selected, "11200-11700 BP")])


@pytest.mark.parametrize(
    ("object_role", "field", "replacement", "match"),
    [
        ("site", "siteid", 3204.0, "identity"),
        ("outer_dataset", "datasetid", 23013.0, "identity"),
        ("unit", "collectionunitid", 4033, "identity"),
        ("inner_dataset", "datasetid", 4162, "identity"),
        ("model", "modelagetype", "Radiocarbon years BP", "chronology model"),
        ("owner", "sampleid", False, "sampleid roster"),
        ("owner", "analysisunitid", False, "analysisunitid roster"),
    ],
)
def test_krag_rejects_foreign_or_untyped_identity(
    krag_source: tuple[dict[str, Any], dict[str, int]],
    object_role: str,
    field: str,
    replacement: object,
    match: str,
) -> None:
    original, identity = krag_source
    raw = deepcopy(original)
    site = raw["rows"][0]["site"]
    unit = site["collectionunit"]
    model = next(
        row["chronology"]["chronology"]
        for row in unit["chronologies"]
        if row["chronology"]["chronologyid"] == 13366
    )
    objects = {
        "site": site,
        "outer_dataset": site["dataset"],
        "unit": unit,
        "inner_dataset": unit["dataset"],
        "model": model,
        "owner": _samples(raw)[0],
    }
    objects[object_role][field] = replacement
    with pytest.raises(ValueError, match=match):
        reconcile_krageholm_chronology(raw, identity, WINDOW)


def test_refused_ages_and_denominator_stay_on_original_owners(
    krag_source: tuple[dict[str, Any], dict[str, int]],
) -> None:
    original, identity = krag_source
    raw = deepcopy(original)
    samples = _samples(raw)
    actual = [
        next(a for a in row["ages"] if a["chronologyid"] == 13366)
        for row in samples[:3]
    ]
    samples[0]["ages"].remove(actual[0])
    actual[1]["ageyounger"], actual[1]["ageolder"] = 400, -1
    actual[2]["ageolder"] = None
    pollen = next(row for row in samples[0]["datum"] if row["element"] == "pollen")
    pollen["value"] = -1
    rows = reconcile_krageholm_chronology(raw, identity, WINDOW)["owners"]
    absent, invalid, point_only = rows[:3]
    assert (
        len(rows) == 96 and absent["analysis_unit_id"] == samples[0]["analysisunitid"]
    )
    assert absent["age_evidence"] == "missing_selected_chronology"
    assert absent["pollen_N"] is None
    assert (
        absent["pollen_denominator_status"]
        == "refused_invalid_or_duplicate_pollen_rows"
    )
    assert absent["point_status"] == invalid["point_status"] == "refused"
    assert invalid["age_evidence"] == "invalid_marginal_bounds"
    assert point_only["age_evidence"] == "missing_marginal_bounds"
    assert point_only["landclim_window_status"] == "assigned"
    assert all(row["marginal_status"] == "unknown" for row in rows[:3])


def test_model_cohort_cannot_be_substituted_with_overlap_only_owner(
    krag_source: tuple[dict[str, Any], dict[str, int]],
) -> None:
    source, identity = krag_source
    ordinary = json.loads(json.dumps(source, default=float))
    owners = reconcile_krageholm_chronology(source, identity, WINDOW)["owners"]
    rows = {owner["sample_id"]: owner for owner in owners}
    rows[233252]["point_status"] = "outside"
    rows[233248]["point_status"] = "selected"
    with pytest.raises(
        ValueError, match="model panel and exact source owner ledgers differ"
    ):
        reconcile_krageholm_model_panel(ROOT, ordinary, owners, WINDOW)
