"""Source sample shares keep native and selected-panel denominators distinct."""

from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    SOURCES,
    _exact_shares,
    _pinned_bytes,
    read_contributions,
    summarize_age_membership,
    summarize_contributions,
)


def account() -> dict[str, Any]:
    samples = []
    for sample_id, pollen, age, young, old in (
        (11, 100, 2800, None, None),
        (12, 200, 3000, 2600, 3300),
    ):
        samples.append(
            {
                "sample_id": sample_id,
                "pollen_N": pollen,
                "pollen_denominator_status": "complete_literal_reported_rows",
                "native_ages": [
                    {
                        "chronologyid": 38422,
                        "age": age,
                        "ageyounger": young,
                        "ageolder": old,
                    }
                ],
            }
        )
    return {
        "chronology_id": 38422,
        "window": [2700, 3200],
        "unassignable_age_sample_ids": [],
        "samples": samples,
        "selected_sample_ids": [11, 12],
        "window_native_pollen_N": 300,
        "taxon_axis": [
            {
                "native_label": "Betula",
                "cells": [
                    {"sample_id": 11, "state": "reported_positive", "count": 10},
                    {"sample_id": 12, "state": "reported_positive", "count": 30},
                ],
            },
            {
                "native_label": "Ulmus",
                "cells": [
                    {"sample_id": 11, "state": "reported_positive", "count": 5},
                    {"sample_id": 12, "state": "reported_positive", "count": 5},
                ],
            },
        ],
    }


def test_shares_flags_and_age_bounds_follow_native_owners() -> None:
    result = summarize_contributions(account())
    assert result["full_pollen_N"] == 300
    assert result["panel_N"] == 50
    first, second = result["samples"]
    assert first["pollen_share"] == pytest.approx(1 / 3)
    assert second["panel_share"] == pytest.approx(35 / 50)
    assert not first["panel_count_at_least_twice_smallest"]
    assert second["panel_count_at_least_twice_smallest"]
    assert first["age_bounds_status"] == "not_reported"
    assert second["age_bounds_status"] == "crosses_window"


def test_missing_panel_is_not_zero_or_admitted_to_pooled_panel() -> None:
    value = account()
    cell = value["taxon_axis"][1]["cells"][1]
    cell.update(
        state="omitted_known_dataset_taxon_conditional_nondetection", count=None
    )
    result = summarize_contributions(value)
    assert result["panel_N"] is None
    assert result["samples"][1]["panel_N"] is None
    assert all(row["panel_share"] is None for row in result["samples"])
    assert result["samples"][1]["panel_counts"]["Ulmus"] is None
    shares = _exact_shares(result)
    assert all(row["panel_share"] is None for row in shares)
    assert shares[0]["pollen_share"] == {"numerator": 1, "denominator": 3}
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions,
    )

    composition = sample_contributions._exact_panel_composition(result)
    assert composition["status"] == "unknown_incomplete_panel"
    assert composition["taxa"] is None


def test_exact_panel_composition_distinguishes_zero_from_omission() -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions,
    )

    value = account()
    for taxon in value["taxon_axis"]:
        for cell in taxon["cells"]:
            cell.update(state="reported_zero", count=0)
    composition = sample_contributions._exact_panel_composition(
        summarize_contributions(value)
    )
    assert composition == {"status": "undefined_zero_panel", "taxa": None}


@pytest.mark.parametrize("mutation", ["duplicate", "unknown_age", "total"])
def test_inconsistent_support_is_refused(mutation: str) -> None:
    value = deepcopy(account())
    if mutation == "duplicate":
        value["samples"][1]["sample_id"] = 11
    elif mutation == "unknown_age":
        value["unassignable_age_sample_ids"] = [99]
    else:
        value["window_native_pollen_N"] = 301
    with pytest.raises(ValueError):
        summarize_contributions(value)


def test_pinned_source_reads_exact_bytes_and_refuses_changes(tmp_path: Path) -> None:
    source = tmp_path / "source.json"
    source.write_bytes(b"original")
    digest = hashlib.sha256(b"original").hexdigest()
    assert _pinned_bytes(source, 8, digest) == b"original"
    source.write_bytes(b"modified")
    with pytest.raises(ValueError, match="identity differs"):
        _pinned_bytes(source, 8, digest)
    source.write_bytes(b"original-extra")
    with pytest.raises(ValueError, match="identity differs"):
        _pinned_bytes(source, 8, digest)


def test_panel_cannot_exceed_reported_full_pollen() -> None:
    value = account()
    value["taxon_axis"][0]["cells"][0]["count"] = 101
    with pytest.raises(ValueError, match="exceeds"):
        summarize_contributions(value)


def _public_repository() -> Path:
    location = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if location is None:
        pytest.skip("public source checkout was not selected")
    return Path(location)


def test_actual_public_source_reader_preserves_native_denominators() -> None:
    result = read_contributions(_public_repository())
    boke, krag = result["sites"]["BOKE"], result["sites"]["KRAG"]
    assert (boke["full_pollen_N"], boke["panel_N"]) == (2553, 675)
    assert (krag["full_pollen_N"], krag["panel_N"]) == (3973, 542)
    assert [row["sample_id"] for row in boke["samples"]] == [552419, 552422, 552421]
    assert [row["sample_id"] for row in krag["samples"]] == [
        233252,
        233253,
        233254,
        233255,
    ]
    assert [
        row["sample_id"]
        for row in boke["samples"]
        if row["panel_count_at_least_twice_smallest"]
    ] == [552421]
    assert all(row["age_bounds_status"] == "not_reported" for row in boke["samples"])
    assert all(row["age_bounds_status"] == "crosses_window" for row in krag["samples"])


def test_actual_public_source_exact_shares_are_bound_and_verified() -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions,
    )

    repository = _public_repository()
    result = read_contributions(repository, include_panel_composition=True)
    boke, krag = result["sites"]["BOKE"], result["sites"]["KRAG"]
    assert boke["exact_panel_composition"]["taxa"] == {
        "Betula": {"numerator": 38, "denominator": 45},
        "Ulmus": {"numerator": 7, "denominator": 45},
    }
    for site in (boke, krag):
        panel = site["exact_panel_composition"]
        for name in ("Betula", "Ulmus"):
            assert Fraction(**panel["taxa"][name]) == Fraction(
                sum(row["panel_counts"][name] for row in site["samples"]),
                site["panel_N"],
            )
    assert boke["exact_shares"][0]["sample_id"] == 552419
    assert krag["exact_shares"][0]["sample_id"] == 233252
    for site in (boke, krag):
        for row, exact in zip(site["samples"], site["exact_shares"], strict=True):
            assert exact["sample_id"] == row["sample_id"]
            assert Fraction(**exact["pollen_share"]) == Fraction(
                row["pollen_N"], site["full_pollen_N"]
            )
            assert Fraction(**exact["panel_share"]) == Fraction(
                row["panel_N"], site["panel_N"]
            )
        assert sum(Fraction(**row["pollen_share"]) for row in site["exact_shares"]) == 1
        assert sum(Fraction(**row["panel_share"]) for row in site["exact_shares"]) == 1
    legacy = deepcopy(result)
    del legacy["exact_panel_scope"]
    for site in legacy["sites"].values():
        del site["exact_panel_composition"]
    sample_contributions.verify_exact_shares(repository, legacy)
    with pytest.raises(ValueError, match="exact shares differ"):
        sample_contributions.verify_exact_shares(
            repository, legacy, require_panel_composition=True
        )
    del legacy["exact_share_scope"]
    for site in legacy["sites"].values():
        del site["exact_shares"]
    assert legacy == read_contributions(repository)
    sample_contributions.verify_exact_shares(
        repository, result, require_panel_composition=True
    )
    for mutation in ("numerator", "denominator", "owner", "source", "composition"):
        tampered = deepcopy(result)
        boke_tampered = tampered["sites"]["BOKE"]
        if mutation in {"numerator", "denominator"}:
            boke_tampered["exact_shares"][0]["pollen_share"][mutation] += 1
        elif mutation == "owner":
            boke_tampered["exact_shares"][0]["sample_id"] += 1
        elif mutation == "source":
            boke_tampered["sha256"] = "0" * 64
        else:
            boke_tampered["exact_panel_composition"]["taxa"]["Betula"]["numerator"] += 1
        with pytest.raises(ValueError, match="exact shares differ"):
            sample_contributions.verify_exact_shares(repository, tampered)


def test_exact_share_verifier_refuses_a_changed_source_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions,
    )

    repository = _public_repository()
    result = read_contributions(repository, include_exact_shares=True)
    name, size, _, dataset, unit, chronology = SOURCES["BOKE"]
    monkeypatch.setitem(
        SOURCES, "BOKE", (name, size, "0" * 64, dataset, unit, chronology)
    )
    with pytest.raises(ValueError, match="Source identity differs"):
        sample_contributions.verify_exact_shares(repository, result)


def test_cli_verifier_refuses_duplicate_nested_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions,
    )

    candidate = tmp_path / "ambiguous.json"
    candidate.write_text('{"sites":{"BOKE":{"sample_id":1,"sample_id":2}}}')
    monkeypatch.setattr(
        "sys.argv",
        [
            "shares",
            "--repository",
            str(tmp_path),
            "--verify-exact-shares",
            str(candidate),
        ],
    )
    with pytest.raises(ValueError, match="Duplicate.*field"):
        sample_contributions.main()


def test_actual_public_reader_refuses_wrong_source_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = _public_repository()
    name, size, _, dataset, unit, chronology = SOURCES["BOKE"]
    monkeypatch.setitem(
        SOURCES, "BOKE", (name, size, "0" * 64, dataset, unit, chronology)
    )
    with pytest.raises(ValueError, match="Source identity differs"):
        read_contributions(repository)


def test_public_reader_refuses_contradictory_chronology_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions as consumer,
    )

    repository = _public_repository()
    original = consumer._pinned_bytes

    def modified(path: Path, size: int, digest: str) -> bytes:
        raw = original(path, size, digest)
        if path.name != SOURCES["BOKE"][0]:
            return raw
        document = json.loads(raw)
        site = next(
            row["site"]
            for row in document["rows"]
            if row["site"]["dataset"]["datasetid"] == 54001
        )
        model = next(
            row["chronology"]
            for row in site["collectionunit"]["chronologies"]
            if row["chronology"]["chronologyid"] == 38422
        )
        model["chronology"]["modelagetype"] = "Radiocarbon years BP"
        return json.dumps(document).encode()

    monkeypatch.setattr(consumer, "_pinned_bytes", modified)
    with pytest.raises(ValueError, match="chronology model"):
        consumer.read_contributions(repository)


def test_marginal_support_keeps_half_open_boundaries_and_unknowns() -> None:
    def row(owner: int, point: int, younger: object, older: object) -> dict[str, Any]:
        return {
            "sample_id": owner,
            "disposition": "in_window" if 2700 <= point < 3200 else "outside_window",
            "selected_age_matches": [
                {
                    "chronologyid": 13366,
                    "agetype": "Calibrated radiocarbon years BP",
                    "age": point,
                    "ageyounger": younger,
                    "ageolder": older,
                }
            ],
        }

    account_value: dict[str, Any] = {
        "window": [2700, 3200],
        "chronology_id": 13366,
        "selected_sample_ids": [2],
        "age_accounting": [
            row(1, 2600, 2500, 2700),
            row(2, 3000, 2900, 3100),
            row(3, 3200, 3200, 3300),
            row(4, 2500, None, None),
            row(5, 2500, 2600, 2400),
            row(6, 3000, 3100, 2900),
            row(7, 2500, None, float("nan")),
        ],
    }
    result = summarize_age_membership(account_value)
    assert result["point_selected_sample_ids"] == [2]
    assert result["marginal_overlap_sample_ids"] == [1, 2]
    assert result["marginal_outside_sample_ids"] == [3]
    assert result["marginal_unknown_sample_ids"] == [4, 5, 6, 7]
    reasons = {row["sample_id"]: row["reason"] for row in result["sample_dispositions"]}
    assert reasons[4] == "missing_marginal_bounds"
    assert reasons[7] == "invalid_marginal_bounds"
    duplicate = deepcopy(account_value)
    duplicate["age_accounting"][0]["selected_age_matches"] *= 2
    with pytest.raises(ValueError, match="chronology"):
        summarize_age_membership(duplicate)


def test_actual_krageholm_point_and_marginal_support_are_distinct() -> None:
    account_value = read_contributions(
        _public_repository(), include_age_membership=True
    )
    membership = account_value["sites"]["KRAG"]["age_membership"]
    assert membership["point_selected_sample_ids"] == [233252, 233253, 233254, 233255]
    assert membership["marginal_overlap_sample_ids"] == list(range(233248, 233260))
    assert len(membership["marginal_unknown_sample_ids"]) == 0
    assert account_value["sites"]["KRAG"]["panel_N"] == 542


@pytest.mark.parametrize(
    "damage", ["missing_chronology", "invalid_bounds", "selected_owner"]
)
def test_public_reader_exposes_unknown_without_claiming_contributions(
    monkeypatch: pytest.MonkeyPatch, damage: str
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions as consumer,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.taxa.native import (
        audit_native_window,
    )

    original = audit_native_window

    def mutate(*args: Any, **kwargs: Any) -> dict[str, Any]:
        value = original(*args, **kwargs)
        if value["dataset_id"] == 23013:
            owner = 233252 if damage == "selected_owner" else 233248
            row = next(r for r in value["age_accounting"] if r["sample_id"] == owner)
            if damage in {"missing_chronology", "selected_owner"}:
                row["selected_age_matches"] = []
            else:
                row["selected_age_matches"][0]["ageyounger"] = float("nan")
            row["disposition"] = "unassignable_selected_age"
            value["unassignable_age_sample_ids"].append(owner)
            if damage == "selected_owner":
                value["selected_sample_ids"].remove(owner)
        return value

    monkeypatch.setattr(consumer, "audit_native_window", mutate)
    repository = _public_repository()
    with pytest.raises(ValueError, match="sample support differs"):
        consumer.read_contributions(repository)
    result = consumer.read_contributions(repository, include_age_membership=True)
    krag = result["sites"]["KRAG"]
    assert krag["source_contribution_status"] == "unavailable_unassignable_ages"
    assert "panel_N" not in krag
    owner = 233252 if damage == "selected_owner" else 233248
    assert owner in krag["age_membership"]["marginal_unknown_sample_ids"]
    assert owner not in krag["age_membership"]["marginal_overlap_sample_ids"]
    assert owner not in krag["age_membership"]["point_selected_sample_ids"]
