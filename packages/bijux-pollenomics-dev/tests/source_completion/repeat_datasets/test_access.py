"""Keep repeat review inside the exact previously evaluated source-use plan."""

from hashlib import sha256
from typing import Any

import pytest

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import (
    InternalResult,
    MaterializationPlan,
    SourceUseRefusal,
    materialize_internal,
)
from bijux_pollenomics_dev.source_completion.repeat_datasets.access import (
    PURPOSE,
    checked_projection,
)


def permitted(*, exports: bool = True, purpose: str = PURPOSE) -> InternalResult:
    """Build a synthetic evaluated source result, never an actual source grant."""
    raw = b"synthetic observations"
    source = SourceIdentity("neotoma:dataset:1", "a" * 64, sha256(raw).hexdigest())
    scopes = [("counts", use) for use in ("analysis", "internal", "derivative")]
    if exports:
        scopes.append(("exports", "internal"))
    records = tuple(
        DecisionRecord(
            ":".join(scope),
            UseRequest(source, *scope, purpose),
            "allow",
            "synthetic-preparer",
            "synthetic-reviewer",
            "independent_reviewer",
            "synthetic-evidence",
        )
        for scope in scopes
    )
    return materialize_internal(
        MaterializationPlan((source,), ("counts",), purpose),
        records,
        context={},
        verify=lambda _record: True,
        load_source=lambda _source: raw,
        compute=lambda _captured: {1: [{"value": 5}]},
        additional_requirements=tuple(scopes[2:]),
    )


def test_exact_evaluated_repeat_projection_is_detached() -> None:
    result = permitted()
    args: dict[str, Any] = {
        "native_key": "neotoma:dataset:1",
        "snapshot": "sha256:" + "a" * 64,
        "data_classes": ("counts",),
    }
    value = checked_projection(result, **args)
    value[1][0]["value"] = 100
    assert checked_projection(result, **args)[1][0]["value"] == 5


@pytest.mark.parametrize(
    "changed",
    [
        {"native_key": "neotoma:dataset:2"},
        {"snapshot": "sha256:" + "b" * 64},
        {"data_classes": ("metadata",)},
    ],
)
def test_foreign_dataset_revision_or_data_class_cannot_be_reused(
    changed: dict[str, Any],
) -> None:
    args: dict[str, Any] = {
        "native_key": "neotoma:dataset:1",
        "snapshot": "sha256:" + "a" * 64,
        "data_classes": ("counts",),
    }
    with pytest.raises(SourceUseRefusal, match="differs"):
        checked_projection(permitted(), **{**args, **changed})


def test_internal_analysis_does_not_imply_derivative_file_export() -> None:
    with pytest.raises(SourceUseRefusal, match="internal-export"):
        checked_projection(
            permitted(exports=False),
            native_key="neotoma:dataset:1",
            snapshot="sha256:" + "a" * 64,
            data_classes=("counts",),
        )


def test_another_scientific_purpose_does_not_transfer_its_grant() -> None:
    with pytest.raises(SourceUseRefusal, match="purpose"):
        checked_projection(
            permitted(purpose="swedish-count-balance"),
            native_key="neotoma:dataset:1",
            snapshot="sha256:" + "a" * 64,
            data_classes=("counts",),
        )
