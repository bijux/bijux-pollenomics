"""Source material fields are retained without inventing mixing or dates."""

from copy import deepcopy
from decimal import Decimal
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.source_controls import (
    source_control_account,
)


def inventory() -> dict[str, dict[str, Any]]:
    return {
        "neotoma:dataset:3": {
            "dataset_id": 3,
            "site_id": 1,
            "collection_unit_id": 2,
            "chronologies": {
                "present": True,
                "value": [
                    {
                        "chronology": {
                            "chronologyid": 9,
                            "chronology": {
                                "notes": "Bacon: hiatus.depths=75; acc.mean=20"
                            },
                            "chroncontrols": [
                                {
                                    "chroncontrolid": 5,
                                    "depth": 1,
                                    "chroncontrolage": 100,
                                    "geochron": {
                                        "geochronmaterialdated": "terrestrial plant macroremains",
                                        "reservoir": Decimal("451.0"),
                                    },
                                },
                                {
                                    "chroncontrolid": 5,
                                    "depth": 2,
                                    "chroncontrolage": 200,
                                    "geochron": {
                                        "geochronmaterialdated": "aquatic bryophytes",
                                        "reservoir": None,
                                    },
                                },
                                {"chroncontrolid": None, "geochron": {}},
                                {"chroncontrolid": 8},
                            ],
                        }
                    }
                ],
            },
        }
    }


def test_literal_material_and_reservoir_fields_are_retained_without_inference() -> None:
    source = inventory()
    original = deepcopy(source)
    result = source_control_account(source)
    controls = result["controls"]
    assert len(controls) == 4
    assert [row["control_ordinal"] for row in controls] == [0, 1, 2, 3]
    assert (
        controls[0]["source_material_classification"]
        == "explicit_terrestrial_source_label_unreviewed"
    )
    assert (
        controls[1]["source_material_classification"]
        == "explicit_aquatic_source_label_unreviewed"
    )
    assert controls[0]["reservoir"]["value"] == Decimal("451.0")
    assert controls[0]["reservoir_unit_and_application"] == "unverified"
    assert controls[1]["reservoir"]["status"] == "null"
    assert controls[2]["geochron_status"] == "empty"
    assert controls[3]["geochron_status"] == "omitted"
    assert all(
        row["independence"] == "not_established_source_occurrence_only"
        for row in controls
    )
    assert result["models"][0]["source_model_notes"]["value"].endswith("acc.mean=20")
    assert result["models"][0]["model_setting_interpretation"].startswith(
        "source_report_only"
    )
    assert result["unit_presence"][0]["control_occurrences"] == 4
    assert source == original


def test_omitted_null_empty_model_containers_and_unknown_labels_stay_distinct() -> None:
    source = inventory()
    field = source["neotoma:dataset:3"]["chronologies"]
    for present, value, expected in (
        (False, None, "omitted"),
        (True, None, "null"),
        (True, [], "empty"),
    ):
        field.update(present=present, value=value)
        result = source_control_account(source)
        assert result["unit_presence"][0]["chronology_container_status"] == expected
        assert not result["controls"]
    source = inventory()
    source["neotoma:dataset:3"]["chronologies"]["value"][0]["chronology"][
        "chroncontrols"
    ][0]["geochron"]["geochronmaterialdated"] = "bulk sediment"
    assert (
        source_control_account(source)["controls"][0]["source_material_classification"]
        == "unknown_or_unclassified_source_material"
    )


def test_foreign_or_malformed_native_owners_are_refused() -> None:
    source = inventory()
    source["neotoma:dataset:3"]["dataset_id"] = 4
    with pytest.raises(ValueError, match="owner"):
        source_control_account(source)
