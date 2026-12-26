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
