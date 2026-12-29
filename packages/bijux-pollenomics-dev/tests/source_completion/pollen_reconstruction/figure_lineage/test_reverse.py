"""Exercise source-version and scope binding of the private reverse view."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.figure_lineage import (
    reverse,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.figure_lineage.records import (
    Record,
)


def test_joint_sources_preserve_scopes_and_refusal() -> None:
    sources = [
        {
            "native_key": f"neotoma:dataset:{number}",
            "source_revision_sha256": "a" * 64,
            "evidence_sha256": "b" * 64,
        }
        for number in (23013, 53999)
    ]
    authorities = [
        {
            "request": {
                "source": dict(source),
                "data_class": "counts",
                "use": "derivative",
                "purpose": "local-comparison",
            }
        }
        for source in sources
    ]
    lineage: dict[str, Any] = {
        "source_authority": {"plan": {"sources": sources}, "authorities": authorities}
    }
    row = Record(
        "private-refusal",
        "conditional-love",
        "Refused",
        "refused",
        None,
        "cover_fraction",
        "infeasible",
        lineage,
    )
    index = reverse.build([row])
    for source in sources:
        found = reverse.lookup(index, source["native_key"])
        assert found["status"] == "selected_relations"
        entry = found["matches"][0]
        assert entry["source"]["use_scopes"] == [
            ["counts", "derivative", "local-comparison"]
        ]
        assert entry["results"][0]["reason"] == "infeasible"
        assert entry["results"][0]["mark_id"] is None
    assert reverse.lookup(index, "neotoma:dataset:54001")["status"] == "unresolved"
    stale = deepcopy(lineage)
    stale["source_authority"]["plan"]["sources"][0]["source_revision_sha256"] = "c" * 64
    with pytest.raises(ValueError, match="no captured use scope"):
        reverse.build(
            [
                Record(
                    "stale",
                    "conditional-love",
                    "Stale",
                    "refused",
                    None,
                    "cover_fraction",
                    "refused",
                    stale,
                )
            ]
        )
