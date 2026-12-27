"""Independent native model keys detect coordinated planner/output omissions."""

from copy import deepcopy
from dataclasses import replace

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.native_reference import (
    NativeReference,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.product_requests import (
    depth_requests,
    native_product_reference,
    scenario_requests,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.scenarios import (
    chronology_scenarios,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.source_preparation import (
    PreparedObservations,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    decode_neotoma_source,
    native_json_text,
)

from .test_scenarios import prepared


def frame() -> PreparedObservations:
    value = prepared()
    register = value.frame
    native = NativeReference(
        register.source_snapshot,
        "a" * 64,
        register.register_sha256,
        tuple(site for site, _country in register.sites),
        register.units,
        register.datasets,
        register.samples,
        (),
    )
    return replace(value, native=native)


def test_all_native_models_methods_quantities_and_depth_keys_match_reference() -> None:
    value = frame()
    scenarios = chronology_scenarios(value)
    planned = (*depth_requests(value.frame), *scenario_requests(value.frame, scenarios))
    assert set(planned) == set(native_product_reference(value))
    assert len(planned) == 2 + 4 * 25 * 2 * 3
    assert sum(key.method == "native_depth_observations" for key in planned) == 2
    assert all(
        key.window == "unbinned_native_depth"
        for key in planned
        if key.method == "native_depth_observations"
    )


def test_same_empty_model_dropped_from_planner_and_returned_rows_is_detected() -> None:
    value = frame()
    scenarios = chronology_scenarios(value)
    omitted = deepcopy(scenarios)
    omitted["profile_windows"] = [
        row for row in omitted["profile_windows"] if row["native_chronology_id"] != 9
    ]
    planned = {*depth_requests(value.frame), *scenario_requests(value.frame, omitted)}
    missing = set(native_product_reference(value)) - planned
    assert len(missing) == 25 * 2 * 3
    assert all(key.chronology == "neotoma:chronology:10:9" for key in missing)


def test_duplicate_model_window_is_not_a_second_request() -> None:
    value = frame()
    scenarios = chronology_scenarios(value)
    scenarios["profile_windows"].append(scenarios["profile_windows"][0])
    with pytest.raises(ValueError, match="repeated"):
        scenario_requests(value.frame, scenarios)


def test_observed_components_cannot_be_co_omitted_with_returned_rows() -> None:
    value = frame()
    scenarios = chronology_scenarios(value)
    planned = {
        *depth_requests(value.frame),
        *(
            key
            for key in scenario_requests(value.frame, scenarios)
            if key.method != "observed_window_profile"
        ),
    }
    missing = set(native_product_reference(value)) - planned
    assert len(missing) == 4 * 25 * 2
    assert {key.method for key in missing} == {"observed_window_profile"}
    assert {key.panel for key in missing} == {
        "requested_open_vegetation",
        "requested_cereals",
    }
    assert all("residual" not in key.panel for key in native_product_reference(value))


def test_native_reference_retains_unidentified_header_occurrences_without_aliases() -> (
    None
):
    value = frame()
    source = decode_neotoma_source(value.chronology_bytes)
    source["model_rosters"]["neotoma:dataset:100"]["chronologies"]["value"].extend(
        [{"chronology": {"chronologyid": None, "chronology": None}} for _ in range(2)]
    )
    value = replace(value, chronology_bytes=native_json_text(source).encode())
    planned = {
        *depth_requests(value.frame),
        *scenario_requests(value.frame, chronology_scenarios(value)),
    }
    expected = set(native_product_reference(value))
    assert planned == expected
    unidentified = [
        key
        for key in expected
        if key.scenario == "unidentified_source_header_occurrence"
    ]
    assert len(unidentified) == 2 * 25 * 2 * 3
    assert all("source_header_occurrence:" in key.chronology for key in unidentified)
