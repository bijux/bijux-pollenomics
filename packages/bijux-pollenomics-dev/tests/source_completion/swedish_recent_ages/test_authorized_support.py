"""The model and depths used in a scenario must match the scoped source."""

from copy import deepcopy
from decimal import Decimal
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_recent_ages.authorized_support import (
    reconcile_authorized_support,
)


def inputs() -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    native_model = {"chronologyid": 9, "chronology": {"isdefault": True}}
    selected = {
        "site_id": 1,
        "collection_unit_id": 2,
        "dataset_id": 3,
        "sample_support": {
            "4": {
                "depth": {"present": True, "value": Decimal("0.1")},
                "thickness": {"present": False, "value": None},
                "analysisunitid": {"present": True, "value": 5},
            }
        },
        "chronologies": {
            "present": True,
            "value": [
                {"chronology": {**native_model, "chroncontrols": [{"depth": 1}]}}
            ],
        },
    }
    samples = [
        {
            "sample_id": "neotoma:sample:4",
            "site_id": "neotoma:site:1",
            "collection_unit_id": "neotoma:collection-unit:2",
            "dataset_id": "neotoma:dataset:3",
            "source_depth": 0.1,
            "source_thickness": None,
            "source_analysis_unit_id": 5,
            "source_payload": {"depth": 0.1, "analysisunitid": 5},
        }
    ]
    model = {
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:2",
        "chronology_id": "neotoma:chronology:2:9",
        "source_payload": native_model,
    }
    return selected, samples, model


def test_native_support_and_model_match() -> None:
    selected, samples, model = inputs()
    reconcile_authorized_support(selected, samples, model)


def test_changed_or_missing_support_is_refused() -> None:
    selected, samples, model = inputs()
    changed = deepcopy(samples)
    changed[0]["source_payload"]["thickness"] = None
    with pytest.raises(ValueError, match="support differs"):
        reconcile_authorized_support(selected, changed, model)
    changed = deepcopy(samples)
    changed[0]["source_depth"] = 0.2
    with pytest.raises(ValueError, match="support differs"):
        reconcile_authorized_support(selected, changed, model)
    with pytest.raises(ValueError, match="roster"):
        reconcile_authorized_support(selected, [], model)


def test_conflicting_native_model_variant_is_refused() -> None:
    selected, samples, model = inputs()
    changed = deepcopy(selected)
    changed["chronologies"]["value"].append(
        {"chronology": {"chronologyid": 9, "chronology": {"isdefault": False}}}
    )
    with pytest.raises(ValueError, match="native models"):
        reconcile_authorized_support(changed, samples, model)
    changed = deepcopy(selected)
    changed["chronologies"]["value"].append({"chronology": {"chronologyid": 9.0}})
    with pytest.raises(ValueError, match="chronology identity"):
        reconcile_authorized_support(changed, samples, model)


def test_sample_support_can_be_checked_without_a_model() -> None:
    selected, samples, _model = inputs()
    reconcile_authorized_support(selected, samples, None)
    changed = deepcopy(samples)
    changed[0]["source_payload"]["depth"] = 0.2
    changed[0]["source_depth"] = 0.2
    with pytest.raises(ValueError, match="support differs"):
        reconcile_authorized_support(selected, changed, None)
