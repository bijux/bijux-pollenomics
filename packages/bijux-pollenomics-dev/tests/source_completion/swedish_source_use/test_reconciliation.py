"""Only actual scoped source authorities may change the unresolved use matrix."""

import json

import pytest

from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_public import (
    _materialize_checked,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.reconciliation import (
    reconcile_public_counts,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.register import (
    UseMatrix,
)


def test_credit_exact_public_source_uses_only() -> None:
    snapshot = "sha256:" + "a" * 64
    body = json.dumps(
        {
            "status": "success",
            "data": [
                {
                    "site": {
                        "collectionunit": {
                            "dataset": {
                                "datasetid": 1,
                                "samples": [{"sampleid": 10, "datum": [{"value": 12}]}],
                            }
                        }
                    }
                }
            ],
        }
    ).encode()
    result = _materialize_checked(1, body, snapshot, "b" * 64, (), {}, None)
    rows = tuple(
        {
            "source_key": f"neotoma:dataset:{identity}",
            "data_class": kind,
            "use": use,
            "permission_status": "not_assessed",
            "authorization": "not_granted",
            "evidence_revision": None,
            "decision_id": None,
        }
        for identity in (1, 2)
        for kind in ("counts", "coordinates")
        for use in ("analysis", "internal", "public")
    )
    matrix = UseMatrix(rows, {"source_snapshot_id": snapshot}, "c" * 64)
    updated = reconcile_public_counts(matrix, {1: result})
    authorized = [
        row
        for row in updated.rows
        if row["authorization"] == "granted_for_declared_use"
    ]
    assert {
        (row["source_key"], row["data_class"], row["use"]) for row in authorized
    } == {
        ("neotoma:dataset:1", "counts", "analysis"),
        ("neotoma:dataset:1", "counts", "internal"),
    }
    assert updated.summary["granted_use_decisions"] == 2
    assert all(row["authorization"] == "not_granted" for row in matrix.rows)
    wrong_revision = _materialize_checked(
        1, body, "sha256:" + "d" * 64, "b" * 64, (), {}, None
    )
    with pytest.raises(ValueError, match="snapshot"):
        reconcile_public_counts(matrix, {1: wrong_revision})
    with pytest.raises(ValueError, match="outside"):
        reconcile_public_counts(matrix, {3: result})
