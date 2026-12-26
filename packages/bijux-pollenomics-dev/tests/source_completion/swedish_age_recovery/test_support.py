"""Recovery support must derive from the granted metadata projection."""

from copy import deepcopy
import json
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics_dev.source_completion.pollen_count_balance.licensed_native import (
    _materialize,
)
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.support import (
    reconcile_recovery_support,
)


class Row:
    def __init__(self, value: dict[str, Any]) -> None:
        self.value = value

    def payload(self) -> dict[str, Any]:
        return self.value


class Evidence:
    def __init__(self, sample: dict[str, Any]) -> None:
        self.sample = sample

    def rows(self, surface: str) -> list[Row]:
        assert surface == "samples"
        return [Row(self.sample)]

    def manifest(self) -> dict[str, str]:
        return {"source_snapshot_id": "sha256:" + "a" * 64}

    def assert_unchanged(self) -> None:
        pass


def test_support_uses_only_detached_name_and_refuses_self_consistent_depth_mutation() -> (
    None
):
    site = {
        "siteid": 1,
        "sitename": "Private name",
        "collectionunit": {
            "collectionunitid": 2,
            "dataset": {
                "datasetid": 3,
                "samples": [{"sampleid": 4, "depth": 1, "datum": []}],
            },
        },
    }
    raw = json.dumps({"rows": [{"site": site}]}).encode()

    def authorized(include_name: bool) -> Any:
        return _materialize(
            raw,
            0,
            3,
            "sha256:" + "a" * 64,
            data_class="metadata",
            purpose="swedish-count-balance",
            authority_sha256="b" * 64,
            reviewer_records=(),
            reviewer_context={},
            verify_reviewer=None,
            include_site_name=include_name,
        )

    sample: dict[str, Any] = {
        "country_code": "SE",
        "sample_id": "neotoma:sample:4",
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:2",
        "dataset_id": "neotoma:dataset:3",
        "source_depth": 1,
        "source_thickness": None,
        "source_analysis_unit_id": None,
        "source_payload": {"depth": 1},
    }
    evidence = cast(NeotomaEvidence, Evidence(sample))
    assert reconcile_recovery_support(evidence, {3: authorized(False)}) == {
        "neotoma:site:1": None
    }
    assert reconcile_recovery_support(evidence, {3: authorized(True)}) == {
        "neotoma:site:1": "Private name"
    }
    altered = deepcopy(sample)
    altered["source_depth"] = 2
    altered["source_payload"]["depth"] = 2
    with pytest.raises(ValueError, match="support differs"):
        reconcile_recovery_support(
            cast(NeotomaEvidence, Evidence(altered)), {3: authorized(True)}
        )


def test_age_presence_is_bound_to_source_owners_and_unit_denominators() -> None:
    from bijux_pollenomics_dev.source_completion.swedish_age_recovery.support import (
        attach_age_presence,
    )

    screen = tuple(
        {
            "sample_id": f"sample:{n}",
            "dataset_id": "dataset:1",
            "collection_unit_id": "unit:1",
            "site_id": "site:1",
        }
        for n in range(4)
    )
    rows = tuple({**row, "age_route": "no_source_age_claim"} for row in screen)
    unit = ({"collection_unit_id": "unit:1", "site_id": "site:1", "sample_count": 4},)
    states = [
        (False, False, 0, 0),
        (True, True, 0, 0),
        (True, False, 0, 0),
        (True, False, 1, 1),
    ]
    presence = {
        row["sample_id"]: {
            "dataset_id": row["dataset_id"],
            "collection_unit_id": row["collection_unit_id"],
            "site_id": row["site_id"],
            "ages_present": present,
            "ages_null": null,
            "native_age_occurrences": count,
            "normalized_age_occurrences": count,
            "typed_or_numeric_age_occurrences": 0,
            "null_valued_age_occurrences": null_records,
            "native_correspondence_verified": True,
        }
        for row, (present, null, count, null_records) in zip(
            screen, states, strict=True
        )
    }
    enriched, units = attach_age_presence(screen, rows, unit, presence)
    assert [row["native_age_field_status"] for row in enriched] == [
        "omitted",
        "null",
        "empty_array",
        "records_present",
    ]
    assert enriched[-1]["null_valued_age_occurrences"] == 1
    assert [
        units[0][f"native_age_{name}_samples"]
        for name in ("omitted", "null", "empty_array", "records_present")
    ] == [1, 1, 1, 1]
    assert (
        units[0]["native_age_occurrences"]
        == units[0]["normalized_age_occurrences"]
        == 1
    )
    assert units[0]["null_valued_age_occurrences"] == 1
    changed = deepcopy(presence)
    changed["sample:3"]["normalized_age_occurrences"] = 0
    with pytest.raises(ValueError, match="not reconciled"):
        attach_age_presence(screen, rows, unit, changed)
    changed = deepcopy(presence)
    changed["sample:3"]["collection_unit_id"] = "unit:other"
    with pytest.raises(ValueError, match="owner differs"):
        attach_age_presence(screen, rows, unit, changed)
    with pytest.raises(ValueError, match="sample roster"):
        attach_age_presence(screen, rows, unit, {})
