"""Joint scenarios preserve source age, model and literal count boundaries."""

from copy import deepcopy
from fractions import Fraction
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    build_age_claim,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics_dev.source_completion.landclim_cereal_screen.source import EDGES
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.joint_scenario import (
    source_scenario,
)


def test_joint_scenario_binds_ages_model_and_literal_cereal() -> None:
    owner = {
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:2",
        "dataset_id": "neotoma:dataset:3",
        "country_code": "SE",
    }
    model_id = "neotoma:chronology:2:9"
    age = {
        "age": 74,
        "ageyounger": -10,
        "ageolder": 152,
        "agetype": "Calibrated radiocarbon years BP",
        "chronologyid": 9,
    }
    sample: dict[str, Any] = {
        "sample_id": "neotoma:sample:4",
        **owner,
        "source_depth": 1,
        "source_thickness": None,
        "source_analysis_unit_id": None,
        "source_payload": {"depth": 1},
    }
    claim = build_age_claim(
        age,
        occurrence=1,
        sample_id=sample["sample_id"],
        dataset_id=owner["dataset_id"],
        collection_unit_id=owner["collection_unit_id"],
        site_id=owner["site_id"],
        country_code="SE",
        default_source_id=None,
        chronology_ids_by_source={"9": model_id},
        source_snapshot_id="source",
        build_id="build",
        orphans=[],
    )
    model = {
        "chronology_id": model_id,
        "site_id": owner["site_id"],
        "collection_unit_id": owner["collection_unit_id"],
        "country_code": "SE",
        "source_payload": {"chronologyid": 9},
    }
    fields: dict[str, Any] = {
        "site_id": 1,
        "collection_unit_id": 2,
        "dataset_id": 3,
        "sample_ages": {"4": {"present": True, "value": [age]}},
        "sample_support": {
            "4": {
                "depth": {"present": True, "value": 1},
                "thickness": {"present": False, "value": None},
                "analysisunitid": {"present": False, "value": None},
            }
        },
        "chronologies": {
            "present": True,
            "value": [{"chronology": {"chronologyid": 9}}],
        },
    }
    surfaces: dict[str, list[dict[str, Any]]] = {
        "samples": [sample],
        "age_claims": [claim],
        "chronologies": [model],
    }

    class Evidence:
        def rows(self, surface: str) -> list[Any]:
            return [
                SimpleNamespace(payload=lambda value=value: deepcopy(value))
                for value in surfaces[surface]
            ]

    observations = {
        4: [
            {
                "variablename": "Poaceae (Cerealia-type)",
                "element": "pollen",
                "elementtype": "pollen",
                "units": "NISP",
                "value": 13,
            }
        ]
    }
    result = source_scenario(
        cast(NeotomaEvidence, Evidence()),
        fields,
        observations,
        chronology_id=model_id,
        shift=Fraction(26),
        edges=EDGES,
    )
    assert result["scenario"]["samples"][0]["shifted_window"] == "100-350"
    assert result["literal_cereal_observations"][0]["count"] == 13
    mixed = deepcopy(observations)
    mixed[4][0]["elementtype"] = "spore"
    refused = source_scenario(
        cast(NeotomaEvidence, Evidence()),
        fields,
        mixed,
        chronology_id=model_id,
        shift=Fraction(26),
        edges=EDGES,
    )
    assert (
        refused["literal_cereal_observations"][0]["status"]
        == "source_label_unqualified"
    )
    assert refused["literal_cereal_observations"][0]["count"] is None
    with pytest.raises(ValueError, match="ambiguous"):
        source_scenario(
            cast(NeotomaEvidence, Evidence()),
            fields,
            {4: observations[4] + mixed[4]},
            chronology_id=model_id,
            shift=Fraction(26),
            edges=EDGES,
        )
    duplicated = {4: observations[4] * 2}
    with pytest.raises(ValueError, match="ambiguous"):
        source_scenario(
            cast(NeotomaEvidence, Evidence()),
            fields,
            duplicated,
            chronology_id=model_id,
            shift=Fraction(26),
            edges=EDGES,
        )
    changed = deepcopy(fields)
    changed["sample_support"]["4"]["depth"]["value"] = 2
    with pytest.raises(ValueError, match="support differs"):
        source_scenario(
            cast(NeotomaEvidence, Evidence()),
            changed,
            observations,
            chronology_id=model_id,
            shift=Fraction(26),
            edges=EDGES,
        )
