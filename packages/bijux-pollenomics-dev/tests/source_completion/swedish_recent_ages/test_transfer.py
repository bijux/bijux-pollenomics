"""The frozen transfer cohort stays distinct from signed source leads."""

from hashlib import sha256
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.swedish_recent_ages.transfer import (
    transfer_comparison,
)

from .test_claims import claim


def inputs() -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    owner = {
        "site_id": "site",
        "collection_unit_id": "neotoma:collection-unit:12",
        "dataset_id": "dataset",
        "country_code": "SE",
    }
    samples = [{"sample_id": "a", **owner}, {"sample_id": "b", **owner}]
    claims = []
    for sid, age in [("a", 74), ("b", -50)]:
        c = claim(age, None, None)
        cast(dict[str, Any], c["source_payload"])["chronologyid"] = 25792
        claims.append(
            {
                **c,
                **owner,
                "subject_type": "sample",
                "subject_id": sid,
                "is_default_chronology": True,
                "chronology_id": "neotoma:chronology:12:25792",
                "chronology_claim_id": "claim-" + sid,
            }
        )
    unit = {
        "collection_unit_id": "neotoma:collection-unit:12",
        "site_id": "site",
        "source_collection_unit_id": 12,
        "source_payload": {"collectionunitid": 12, "colldate": "1997-02-01"},
    }
    model = {
        "chronology_id": "neotoma:chronology:12:25792",
        "collection_unit_id": "neotoma:collection-unit:12",
        "site_id": "site",
        "source_is_default_assertion": True,
        "source_payload": {"chronologyid": 25792, "chronology": {"isdefault": True}},
    }
    targets = [
        {
            "site_id": "site",
            "collection_unit_id": "neotoma:collection-unit:12",
            "dataset_id": "dataset",
            "source_samples": 2,
            "selected_samples": 1,
            "selected_sample_ids_sha256_newline_utf8": sha256(b"a\n").hexdigest(),
        }
    ]
    return samples, claims, [unit], [model], targets


def test_signed_point_remains_a_lead_and_flags_post_collection() -> None:
    result = transfer_comparison(*inputs())
    site = result["sites"][0]
    assert (
        site["source_samples"],
        site["legacy_point_selected"],
        site["signed_source_point_leads"],
    ) == (2, 1, 1)
    assert site["collection_year_relations"] == {
        "source_point_after_collection_year": 1
    }
    assert (
        result["chronology_selected"] is False
        and result["scientific_admission"] is False
    )


@pytest.mark.parametrize(
    "mutation", ["default", "native_id", "duplicate_sample", "missing_model"]
)
def test_source_and_model_conflicts_are_refused(mutation: str) -> None:
    samples, claims, units, models, targets = inputs()
    if mutation == "default":
        models[0]["source_payload"]["chronology"]["isdefault"] = 1
    elif mutation == "native_id":
        claims[0]["source_payload"]["chronologyid"] = True
    elif mutation == "duplicate_sample":
        samples[1]["sample_id"] = "a"
    else:
        models = []
    with pytest.raises(ValueError):
        transfer_comparison(samples, claims, units, models, targets)
