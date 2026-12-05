"""Source chronology evidence used by quality diagnostic tests."""

from typing import Any


def source() -> dict[str, list[dict[str, Any]]]:
    owner = {
        "dataset_id": "dataset:one",
        "collection_unit_id": "core:one",
        "site_id": "site:one",
        "country_code": "SE",
    }
    samples = [
        {
            **owner,
            "sample_id": f"sample:{i}",
            "source_depth": depth,
            "source_payload": {"depth": depth},
        }
        for i, depth in enumerate([0, 10, 30], 1)
    ]
    ages = [
        {
            **owner,
            "chronology_claim_id": f"age:{i}",
            "subject_id": f"sample:{i}",
            "subject_type": "sample",
            "chronology_id": "model:one",
            "source_age_type": "Calendar years BP",
            "source_age_unit": "year",
            "source_age_value": age,
            "younger_bp": age,
            "older_bp": age,
            "comparability_status": "comparable",
        }
        for i, age in enumerate([100, 500, 400], 1)
    ]
    model = {
        "chronology_id": "model:one",
        "collection_unit_id": "core:one",
        "site_id": "site:one",
        "country_code": "SE",
        "source_payload": {
            "chronology": {
                "modelagetype": "Calendar years BP",
                "agerange": {"ageboundyounger": 150, "ageboundolder": 450},
            }
        },
    }
    controls = [
        {
            "chronology_control_id": f"control:{i}",
            "chronology_id": "model:one",
            "collection_unit_id": "core:one",
            "site_id": "site:one",
            "country_code": "SE",
            "source_payload": {"depth": depth},
        }
        for i, depth in enumerate([5, 20], 1)
    ]
    return {
        "samples": samples,
        "age_claims": ages,
        "chronologies": [model],
        "chronology_controls": controls,
        "conflicts": [],
    }
