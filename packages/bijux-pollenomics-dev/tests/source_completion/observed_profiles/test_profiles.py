"""Native source profiles preserve zeros, omissions, units and ownership."""

from __future__ import annotations

from copy import deepcopy
import csv
from decimal import Decimal
from io import StringIO
import json
from typing import Any
from xml.etree import ElementTree as ET

import pytest

from bijux_pollenomics_dev.source_completion.pollen_count_balance.products import (
    csv_bytes,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.endpoint_products import (
    event_strips_svg,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.profiles import (
    build_profiles,
    measurement_status,
    sample_support,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.render import (
    depth_axis,
    svg_bytes,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    native_json_text,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    OBSERVED_PROFILES,
)


def counts() -> dict[str, Any]:
    samples = []
    for identity, site, dataset, depth in (
        (1, 1, 1, 0),
        (2, 1, 1, 10),
        (3, 1, 1, 20),
        (4, 2, 2, None),
    ):
        samples.append(
            {
                "sample_id": f"neotoma:sample:{identity}",
                "site_id": f"neotoma:site:{site}",
                "collection_unit_id": f"neotoma:collection-unit:{dataset}",
                "dataset_id": f"neotoma:dataset:{dataset}",
                "country_code": "SE" if site == 1 else "UNASSIGNED",
                "source_use_status": "permitted",
                "reported_sums_by_exact_unit": '{"NISP": "20"}',
                "source_sample_support": json.dumps(
                    {
                        "depth": {"present": True, "value": depth},
                        "source_sample_ordinal": identity - 1,
                    }
                ),
            }
        )
    observations = []
    for sample in (samples[0], samples[2]):
        observations.append(
            {
                **{
                    key: sample[key]
                    for key in (
                        "sample_id",
                        "site_id",
                        "collection_unit_id",
                        "dataset_id",
                        "country_code",
                    )
                },
                "observation_id": "obs:" + sample["sample_id"],
                "variable_id": "literal-native-channel",
                "source_taxon_id": 3926,
                "source_reported_name": "Secale cereale",
                "source_unit": "NISP",
                "source_element": "pollen",
                "source_element_type": "pollen",
                "source_context": None,
                "source_use_status": "permitted",
                "native_pollen_status": "literal_source_pollen",
                "exact_numeric_value": "2" if sample is samples[0] else "0",
                "reader_count_status": "count_candidate",
            }
        )
    return {
        "samples": samples,
        "observations": observations,
        "register_sha256": "a" * 64,
        "source_snapshot_id": "source-snapshot",
        "source_use": {
            "purpose": OBSERVED_PROFILES,
            "source_qualifications": {
                "neotoma:dataset:1": {
                    "latitude_band": {
                        "band": "[55,58) degrees north",
                        "reason": "whole_source_geometry",
                    }
                },
                "neotoma:dataset:2": {
                    "latitude_band": {
                        "band": "unresolved",
                        "reason": "coordinate_use_refused",
                    }
                },
            },
        },
    }


def test_all_sites_and_samples_survive_missing_age_depth_and_channel() -> None:
    product = build_profiles(counts())
    assert product["coverage"]["sites"] == 2
    assert product["coverage"]["samples"] == 4
    assert product["coverage"]["source_observation_occurrences"] == 2
    assert len(product["samples"]) == 4
    assert product["sites"][0]["depth_sample_count"] == 3
    assert product["sites"][1]["depth_panel_status"].startswith("unavailable")
    assert product["sites"][1]["profiles"][0]["missing_depth_reasons"] == {
        "missing_source_depth": 1
    }
    assert product["coverage"]["country_assignments"] == {"SE": 1, "UNASSIGNED": 1}
    gaps = product["coverage"]["retained_age_gap_by_country"]
    assert gaps["SE"]["site_ids"] == ["neotoma:site:1"]
    assert gaps["UNASSIGNED"]["site_ids"] == ["neotoma:site:2"]
    assert gaps["SE"]["sites_with_numeric_pollen_depth_panel"] == 1
    assert gaps["UNASSIGNED"]["sites_with_qualified_depth"] == 0
    assert "not_an_approved_chronology_criterion" in gaps["SE"]["criterion"]


@pytest.mark.parametrize(
    "depth", [Decimal("0.100000000000000000001"), Decimal("1e1000000")]
)
def test_exact_depth_survives_support_csv_and_both_svg_tooltips(depth: Decimal) -> None:
    raw = counts()
    raw["samples"][0]["source_sample_support"] = native_json_text(
        {"depth": {"present": True, "value": depth}, "source_sample_ordinal": 0}
    )
    product = build_profiles(raw)
    assert product["samples"][0]["depth"] == depth
    assert isinstance(product["samples"][0]["depth"], Decimal)
    rows = list(csv.DictReader(StringIO(csv_bytes(product["samples"]).decode())))
    assert rows[0]["depth"] == str(depth)
    site = product["sites"][0]
    observations = [
        row for row in product["observations"] if row["site_id"] == site["site_id"]
    ]
    displays = (
        svg_bytes(site, observations, {}),
        event_strips_svg(
            site,
            [
                {
                    **row,
                    "historical_status": "reported_positive",
                    "positive_observation_ids": [],
                }
                for row in observations
            ],
            {},
        ),
    )
    for display in displays:
        titles = ET.fromstring(display).findall(".//{*}circle/{*}title")
        assert any(
            json.loads(title.text or "{}", parse_float=Decimal).get("depth") == depth
            for title in titles
        )


def test_refused_support_is_not_decoded_or_given_a_depth() -> None:
    raw = counts()
    sample = raw["samples"][0]
    sample["source_use_status"] = "blocked"
    sample["source_sample_support"] = '{"depth": NaN}'
    for row in raw["observations"]:
        if row["sample_id"] == sample["sample_id"]:
            row["source_use_status"] = "blocked"
    assert sample_support(sample)["depth_status"] == "source_count_use_refused"
    result = build_profiles(raw)
    denied = next(
        row for row in result["samples"] if row["sample_id"] == sample["sample_id"]
    )
    assert denied["depth"] is None
    assert denied["depth_status"] == "source_count_use_refused"


@pytest.mark.parametrize(
    "values",
    [
        [Decimal("-1e1000000"), Decimal(0), Decimal("1e1000000")],
        [
            Decimal("1.0000000000000000000000000000001"),
            Decimal("1.0000000000000000000000000000002"),
            Decimal("1.0000000000000000000000000000003"),
        ],
    ],
)
def test_depth_axis_bounds_only_drawing_coordinates(values: list[Decimal]) -> None:
    lower, upper, positions = depth_axis(values)
    assert (lower, upper) == (values[0], values[-1])
    assert positions == [0.0, 0.5, 1.0]


def test_zero_is_observed_but_missing_middle_is_unknown() -> None:
    rows = build_profiles(counts())["observations"]
    by_sample = {row["sample_id"]: row for row in rows}
    assert by_sample["neotoma:sample:1"]["observation_status"] == "reported_positive"
    assert (
        by_sample["neotoma:sample:2"]["observation_status"]
        == "unreported_not_measured_zero"
    )
    assert by_sample["neotoma:sample:2"]["exact_numeric_value"] is None
    assert by_sample["neotoma:sample:3"]["observation_status"] == "reported_zero"
    assert all(row["terrestrial_percentage"] is None for row in rows)
    assert all("vegetation_cover" not in row for row in rows)


def test_reversed_native_order_requires_reconciliation() -> None:
    raw = counts()
    for sample in raw["samples"][:3]:
        fields = json.loads(sample["source_sample_support"])
        fields["source_sample_ordinal"] = 2 - fields["source_sample_ordinal"]
        sample["source_sample_support"] = json.dumps(fields)
    site = build_profiles(raw)["sites"][0]
    assert (
        site["profiles"][0]["depth_order_status"]
        == "requires_depth_order_reconciliation"
    )
    assert site["plotted_occurrences"] == 2
    assert site["recurrence_status"].startswith("unavailable")


def test_other_dataset_does_not_donate_a_missing_channel() -> None:
    raw = counts()
    product = build_profiles(raw)
    rows = [
        row for row in product["observations"] if row["site_id"] == "neotoma:site:2"
    ]
    assert len(rows) == 1
    assert rows[0]["variable_id"] is None
    assert rows[0]["observation_status"] == "unavailable_no_reported_source_channels"


def test_duplicate_occurrences_are_not_merged_or_summed() -> None:
    raw = counts()
    duplicate = {
        **raw["observations"][0],
        "observation_id": "second-distinct-occurrence",
    }
    raw["observations"].append(duplicate)
    rows = build_profiles(raw)["observations"]
    assert sum(row["sample_id"] == "neotoma:sample:1" for row in rows) == 2
    assert all(
        row["same_sample_channel_occurrences"] == 2
        for row in rows
        if row["sample_id"] == "neotoma:sample:1"
    )


@pytest.mark.parametrize(
    "field,value",
    [("site_id", "other"), ("collection_unit_id", "other"), ("dataset_id", "other")],
)
def test_cross_owner_occurrence_refuses(field: str, value: str) -> None:
    raw = counts()
    raw["observations"][0][field] = value
    with pytest.raises(ValueError, match="owner"):
        build_profiles(raw)


def test_non_native_or_denied_values_do_not_become_observed_pollen() -> None:
    row = counts()["observations"][0]
    assert (
        measurement_status({**row, "source_use_status": "blocked"})
        == "source_use_blocked"
    )
    assert (
        measurement_status({**row, "native_pollen_status": "not_literal_source_pollen"})
        == "not_literal_source_pollen"
    )
    assert (
        measurement_status({**row, "exact_numeric_value": "0.125"})
        == "reported_positive"
    )
    assert (
        measurement_status({**row, "exact_numeric_value": "-1"})
        == "source_value_unavailable"
    )


@pytest.mark.parametrize(
    "alias", ["depthunits", "depthunit", "depth_unit", "depth_units"]
)
def test_explicit_non_cm_unit_refuses_all_provider_aliases(alias: str) -> None:
    sample = deepcopy(counts()["samples"][0])
    fields = json.loads(sample["source_sample_support"])
    fields[alias] = {"present": True, "value": "m"}
    sample["source_sample_support"] = json.dumps(fields)
    assert sample_support(sample)["depth_status"] == "explicit_depth_unit_contradiction"
    assert sample_support(sample)["depth"] is None


def test_documented_provider_unit_never_implies_measured_precision() -> None:
    support = sample_support(counts()["samples"][0])
    assert support["depth"] == 0 and support["depth_unit"] == "cm"
    assert (
        support["unit_basis"]
        == "documented_neotoma_cm_midpoint_and_sample_owned_calendar_bp"
    )
    assert "precision" not in support
