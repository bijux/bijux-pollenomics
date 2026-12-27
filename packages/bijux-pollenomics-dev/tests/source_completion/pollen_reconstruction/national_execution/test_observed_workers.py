"""Site workers preserve native products without borrowing another site's inputs."""

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.chronology import source_support
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution import (
    observed_workers as module,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.planning import (
    RegisteredFrame,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles import (
    profiles,
    render,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    decode_neotoma_source,
    native_json_text,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    OBSERVED_PROFILES,
)

ROOT = Path(__file__).resolve().parents[6]


def inputs() -> tuple[dict[str, Any], RegisteredFrame]:
    frame = RegisteredFrame(
        "a" * 64,
        "synthetic-source",
        ((1, "SE"), (2, "UNASSIGNED")),
        ((1, 10), (2, 20)),
        ((1, 10, 100), (2, 20, 200)),
        ((1, 10, 100, 1000), (2, 20, 200, 2000)),
    )
    samples = []
    observations = []
    for site, unit, dataset, sample in frame.samples:
        owner = {
            "sample_id": f"neotoma:sample:{sample}",
            "site_id": f"neotoma:site:{site}",
            "collection_unit_id": f"neotoma:collection-unit:{unit}",
            "dataset_id": f"neotoma:dataset:{dataset}",
            "country_code": dict(frame.sites)[site],
            "source_use_status": "permitted",
        }
        samples.append(
            {
                **owner,
                "reported_sums_by_exact_unit": '{"NISP":"2"}',
                "source_sample_support": native_json_text(
                    {
                        "source_sample_ordinal": 0,
                        "depth": {
                            "present": True,
                            "value": Decimal("0.100000000000000000001")
                            if site == 1
                            else None,
                        },
                    }
                ),
            }
        )
        observations.append(
            {
                **owner,
                "observation_id": f"observation:{sample}",
                "variable_id": "native:variable:1",
                "source_taxon_id": 29,
                "source_reported_name": "Betula",
                "source_unit": "NISP",
                "source_element": "pollen",
                "source_element_type": "pollen",
                "source_context": None,
                "native_pollen_status": "literal_source_pollen",
                "exact_numeric_value": "0" if site == 1 else "2",
            }
        )
    return {
        "samples": samples,
        "observations": observations,
        "register_sha256": frame.register_sha256,
        "source_snapshot_id": frame.source_snapshot,
        "source_use": {
            "purpose": OBSERVED_PROFILES,
            "source_qualifications": {},
        },
    }, frame


def test_real_profile_owner_preserves_zero_exact_depth_and_unavailable_site() -> None:
    counts, frame = inputs()
    jobs = module.prepare_observed_jobs(counts, frame, ROOT)
    products = [module.compute_observed_site(job) for job in jobs]
    supported = decode_neotoma_source(products[0].summary_bytes)
    unavailable = decode_neotoma_source(products[1].summary_bytes)
    assert supported["site"]["plotted_occurrences"] == 1
    assert unavailable["site"]["depth_panel_status"].startswith("unavailable")
    assert b"0.100000000000000000001" in dict(products[0].peers)["sample-depth.csv"]
    assert b"reported_zero" in dict(products[0].peers)["observations.csv"]
    assert b"neotoma:sample:2000" not in jobs[0].counts_bytes


def test_registered_site_and_dataset_without_samples_remain_explicitly_unavailable() -> (
    None
):
    counts, frame = inputs()
    frame = replace(frame, samples=frame.samples[:1])
    counts["samples"] = counts["samples"][:1]
    counts["observations"] = counts["observations"][:1]
    job = module.prepare_observed_jobs(counts, frame, ROOT)[1]
    result = module.compute_observed_site(job)
    site = decode_neotoma_source(result.summary_bytes)["site"]
    assert site["site_id"] == "neotoma:site:2"
    assert site["sample_count"] == 0
    assert site["profiles"][0]["dataset_id"] == "neotoma:dataset:200"
    assert site["profiles"][0]["collection_unit_ids"] == ["neotoma:collection-unit:20"]
    assert site["depth_panel_status"].startswith("unavailable")
    assert b"unavailable" in dict(result.peers)["native-depth.svg"]


def test_order_and_unrelated_site_do_not_change_site_product() -> None:
    counts, frame = inputs()
    original = module.compute_observed_site(
        module.prepare_observed_jobs(counts, frame, ROOT)[0]
    )
    reordered = deepcopy(counts)
    reordered["samples"].reverse()
    reordered["observations"].reverse()
    reordered["observations"][0]["exact_numeric_value"] = "999"
    changed = module.compute_observed_site(
        module.prepare_observed_jobs(reordered, frame, ROOT)[0]
    )
    assert original == changed
    assert original.identity == changed.identity


@pytest.mark.parametrize("mutation", ["drop", "duplicate", "owner", "country"])
def test_sample_roster_is_checked_against_independent_registered_owners(
    mutation: str,
) -> None:
    counts, frame = inputs()
    if mutation == "drop":
        counts["samples"].pop()
    elif mutation == "duplicate":
        counts["samples"].append(counts["samples"][0])
    elif mutation == "owner":
        counts["samples"][0]["dataset_id"] = "neotoma:dataset:200"
    else:
        counts["samples"][0]["country_code"] = "UNASSIGNED"
    with pytest.raises(ValueError, match="Observed sample"):
        module.prepare_observed_jobs(counts, frame, ROOT)


def test_foreign_observation_owner_refuses_before_computing() -> None:
    counts, frame = inputs()
    counts["observations"][0]["site_id"] = "neotoma:site:2"
    with pytest.raises(ValueError, match="foreign registered owner"):
        module.prepare_observed_jobs(counts, frame, ROOT)


def test_changed_producer_pin_refuses_before_computing() -> None:
    counts, frame = inputs()
    job = module.prepare_observed_jobs(counts, frame, ROOT)[0]
    changed = replace(job, producer_pins=(("wrong.py", "b" * 64),))
    with pytest.raises(ValueError, match="producer changed"):
        module.compute_observed_site(changed)


def test_same_directory_wrong_producer_and_foreign_callable_refuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    correct = profiles.__file__
    monkeypatch.setattr(profiles, "__file__", render.__file__)
    with pytest.raises(ValueError, match="another source owner"):
        module.producer_inventory(ROOT)
    monkeypatch.setattr(profiles, "__file__", correct)
    monkeypatch.setattr(render, "svg_bytes", render.unavailable_events_svg)
    with pytest.raises(ValueError, match="callable has a foreign owner"):
        module.producer_inventory(ROOT)


def test_transitive_depth_helper_and_source_contract_are_checked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pins = dict(module.producer_inventory(ROOT))
    for suffix in ("source_support.py", "quality.py", "neotoma_json.py"):
        assert any(name.endswith(suffix) for name in pins)
    monkeypatch.setattr(profiles, "_number", source_support._unit_contradiction)
    with pytest.raises(ValueError, match="helper.*foreign owner"):
        module.producer_inventory(ROOT)
