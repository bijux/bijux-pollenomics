"""Consume source-use results without broadening their dataset or intended use."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from bijux_pollenomics.evidence.source_use.materialization import (
    InternalResult,
    SourceUseRefusal,
)

PURPOSE = "swedish-repeat-dataset-review"


def checked_projection(
    result: InternalResult,
    *,
    native_key: str,
    snapshot: str,
    data_classes: tuple[str, ...],
) -> dict[Any, Any]:
    """Require exact source scope and private derivative/export authorities.

    These authorities were evaluated by the upstream materialization boundary.
    The caller must preserve that transaction's decision context and source
    custody. This check does not authenticate a licence or scientific model.
    """
    if not isinstance(result, InternalResult) or len(result.plan.sources) != 1:
        raise SourceUseRefusal("An evaluated single-source result is required")
    source = result.plan.sources[0]
    if (
        source.native_key != native_key
        or snapshot != "sha256:" + source.source_revision_sha256
        or result.plan.purpose != PURPOSE
        or result.plan.data_classes != data_classes
    ):
        raise SourceUseRefusal("Repeat source revision, purpose or data class differs")
    required = {
        (kind, use)
        for kind in data_classes
        for use in ("analysis", "internal", "derivative")
    } | {("exports", "internal")}
    represented = {
        (authority.request.data_class, authority.request.use)
        for authority in result.authorities
        if authority.request.source == source and authority.request.purpose == PURPOSE
    }
    if not required <= represented:
        raise SourceUseRefusal(
            "Repeat derivative or internal-export authority is missing"
        )
    value = result.value
    if not isinstance(value, Mapping):
        raise ValueError("Repeat source projection must be an identified mapping")
    return dict(value)
