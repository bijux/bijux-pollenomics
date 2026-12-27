"""Planner omissions are compared with separate native-source reference owners."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.completeness.audit import (
    RunOutcome,
    reconcile_requests,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.planning import (
    RegisteredFrame,
    _register_owners,
    native_expected_requests,
    plan_requests,
    read_registered_frame,
    reconcile_native_frame,
    source_windows,
)

from .test_native_reference import part, reference


def rows() -> list[dict[str, Any]]:
    result = []
    for site, country in ((1, "SE"), (2, "UNASSIGNED")):
        common = {
            "site_id": f"neotoma:site:{site}",
            "source_site_id": site,
            "country_code": country,
        }
        unit = f"neotoma:collection-unit:{site * 10}"
        dataset = f"neotoma:dataset:{site * 100}"
        result.extend(
            [
                {**common, "entity_kind": "site"},
                {
                    **common,
                    "entity_kind": "collection_unit",
                    "collection_unit_id": unit,
                },
                {
                    **common,
                    "entity_kind": "dataset",
                    "collection_unit_id": unit,
                    "dataset_id": dataset,
                },
                {
                    **common,
                    "entity_kind": "sample",
                    "collection_unit_id": unit,
                    "dataset_id": dataset,
                    "sample_id": f"neotoma:sample:{site * 1000}",
                },
            ]
        )
    return result


def frame(data: list[dict[str, Any]]) -> RegisteredFrame:
    return _register_owners(data, digest="b" * 64, snapshot="synthetic")


def test_native_and_register_routes_agree_without_sharing_selection_code() -> None:
    native = reference(part())
    planned = frame(rows()[::-1])
    audit = reconcile_native_frame(native, planned)
    assert audit["equal"] is True
    assert audit["countries"] == {"SE": 1, "UNASSIGNED": 1}
    assert audit["registered_sites_without_scoped_datasets"] == []
    assert audit["registered_units_without_scoped_datasets"] == []
    assert set(native_expected_requests(native)) == set(plan_requests(planned))
    assert len(plan_requests(planned)) == 2 * 25 * 3
    assert all(
        native.owner_digest(site) == planned.owner_digest(site) for site in native.sites
    )
    assert source_windows()[:2] == ("0-100 BP", "100-350 BP")
    assert source_windows()[-1] == "11200-11700 BP"


def test_same_site_dropped_from_planner_and_results_is_still_missing() -> None:
    native = reference(part())
    planned = frame([row for row in rows() if row["site_id"] != "neotoma:site:2"])
    assert reconcile_native_frame(native, planned)["equal"] is False
    jobs = plan_requests(planned)
    outcomes = [
        RunOutcome(key, "ineligible", "not_attempted", "not_qualified") for key in jobs
    ]
    audit = reconcile_requests(native_expected_requests(native), jobs, outcomes, jobs)
    assert audit["operationally_complete"] is False
    assert len(audit["differences"]["planned"]["missing"]) == 75


def test_equal_sample_totals_do_not_hide_changed_native_owner_chains() -> None:
    native = reference(part())
    changed = rows()
    samples = [row for row in changed if row["entity_kind"] == "sample"]
    samples[0]["sample_id"], samples[1]["sample_id"] = (
        samples[1]["sample_id"],
        samples[0]["sample_id"],
    )
    planned = frame(changed)
    assert len(native.samples) == len(planned.samples)
    audit = reconcile_native_frame(native, planned)
    assert audit["equal"] is False
    assert audit["differences"]["samples"]["missing"]
    assert all(
        native.owner_digest(site) != planned.owner_digest(site) for site in native.sites
    )


def test_zero_dataset_parents_are_visible_but_need_independent_native_evidence() -> (
    None
):
    added = rows()
    added.append(
        {
            "entity_kind": "site",
            "site_id": "neotoma:site:3",
            "source_site_id": 3,
            "country_code": "SE",
        }
    )
    added.append(
        {
            "entity_kind": "collection_unit",
            "site_id": "neotoma:site:1",
            "collection_unit_id": "neotoma:collection-unit:99",
            "country_code": "SE",
        }
    )
    planned = frame(added)
    audit = reconcile_native_frame(reference(part()), planned)
    assert audit["equal"] is False
    assert audit["registered_sites_without_scoped_datasets"] == [3]
    assert audit["registered_units_without_scoped_datasets"] == [99]
    assert len(plan_requests(planned)) == 3 * 25 * 3


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate_dataset",
        "wrong_unit_namespace",
        "foreign_sample",
        "boolean_native_site",
    ],
)
def test_register_owner_representations_cannot_create_independent_sources(
    mutation: str,
) -> None:
    changed = deepcopy(rows())
    if mutation == "duplicate_dataset":
        changed.append(changed[2])
    elif mutation == "wrong_unit_namespace":
        changed[1]["collection_unit_id"] = "neotoma:collectionunit:10"
    elif mutation == "foreign_sample":
        changed[3]["dataset_id"] = "neotoma:dataset:200"
    else:
        changed[0]["source_site_id"] = True
    with pytest.raises(ValueError):
        frame(changed)


def test_actual_register_byte_identity_is_checked_before_parquet_projection(
    tmp_path: Path,
) -> None:
    source = tmp_path / "register.parquet"
    source.write_bytes(b"unverified contents")
    with pytest.raises(ValueError, match="pinned source edition"):
        read_registered_frame(
            source, expected_sha256=sha256(b"reviewed contents").hexdigest()
        )


def test_shared_planner_output_window_omission_does_not_change_native_reference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution import (
        planning,
    )

    native = reference(part())
    windows = source_windows()
    monkeypatch.setattr(planning, "source_windows", lambda: windows[:-1])
    jobs = plan_requests(frame(rows()))
    outcomes = [
        RunOutcome(key, "ineligible", "not_attempted", "not_qualified") for key in jobs
    ]
    audit = reconcile_requests(native_expected_requests(native), jobs, outcomes, jobs)
    assert audit["operationally_complete"] is False
    assert len(audit["differences"]["planned"]["missing"]) == 2 * 3
