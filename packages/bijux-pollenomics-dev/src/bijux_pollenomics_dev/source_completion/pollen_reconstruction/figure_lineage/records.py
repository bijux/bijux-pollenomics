"""Stable result and mark identities for the selected lineage products."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Layer = Literal[
    "published-grid", "native-pollen", "regional-reveals", "conditional-love"
]
Status = Literal["represented", "conditional", "unavailable", "refused"]
Unit = Literal["percentage_points", "percent_cover", "cover_fraction", "literal_nisp"]


@dataclass(frozen=True)
class Record:
    """One exact numeric or unavailable result and its verified source boundary."""

    result_id: str
    layer: Layer
    label: str
    status: Status
    value: str | None
    unit: Unit
    scope: str
    lineage: dict[str, object]

    @property
    def mark_id(self) -> str | None:
        """Only a represented value can supply a mark in the trace view."""
        return f"mark-{self.result_id}" if self.value is not None else None
